"""Measure rendered content after controlled request changes."""
import argparse
from collections import defaultdict
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import html
from http.client import HTTPConnection, HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import queue
import re
import subprocess
import tempfile
from threading import Thread

HOST = "127.0.0.1"
PUBLIC_HOST = "httpbingo.org"
PUBLIC_PATH = "/user-agent"
HEADERS = ("User-Agent", "Accept-Language", "Sec-CH-UA-Mobile")
BASELINE = {"User-Agent": "ProfileStudy/Desktop", "Accept-Language": "en-US",
            "Sec-CH-UA-Mobile": "?0"}
CASES = {
    "baseline": ({}, {}),
    "user-agent": ({"User-Agent": "ProfileStudy/Mobile"}, {}),
    "language": ({"Accept-Language": "fr-FR"}, {}),
    "client-hint": ({"Sec-CH-UA-Mobile": "?1"}, {}),
    "telemetry": ({}, {"viewportWidth": 390}),
}
PAGE = b"""<!doctype html><html lang="en"><meta charset="utf-8">
<title>Browser profile study</title><h1>Browser profile study</h1>
<pre id="result">Waiting for result</pre>
<script>
const result = document.querySelector('#result');
const request = new XMLHttpRequest();
request.open('POST', '/telemetry', false);
request.setRequestHeader('Content-Type', 'application/json');
request.send(JSON.stringify({ viewportWidth: innerWidth }));
result.textContent = request.status === 200 ? request.responseText : 'Request failed';
</script></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def send_body(self, status, body, content_type="text/plain"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_telemetry(self):
        length = int(self.headers.get("Content-Length", 0))
        if not 0 < length <= 1024:
            raise ValueError("Invalid telemetry length")
        return json.loads(self.rfile.read(length))


class Fixture(Handler):
    def do_GET(self):
        if self.path == "/":
            self.send_body(200, PAGE, "text/html; charset=utf-8")
        else:
            self.send_body(404, b"Unknown fixture path")

    def do_POST(self):
        if self.path != "/telemetry":
            self.send_body(404, b"Unknown fixture path")
            return
        telemetry = self.read_telemetry()
        record = {
            "greeting": "Bonjour" if self.headers["Accept-Language"] == "fr-FR" else "Hello",
            "agent": "mobile" if self.headers["User-Agent"].endswith("/Mobile") else "desktop",
            "navigation": "compact" if self.headers["Sec-CH-UA-Mobile"] == "?1" else "expanded",
            "layout": "narrow" if telemetry["viewportWidth"] < 600 else "wide",
        }
        self.send_body(200, json.dumps(record).encode(), "application/json")


class Proxy(Handler):
    def do_GET(self):
        if self.path == "/" and self.server.origin_port:
            self.relay()
        elif self.path == PUBLIC_PATH and not self.server.origin_port:
            self.relay()
        else:
            self.send_body(404, b"Unknown proxy path")

    def do_POST(self):
        if self.path == "/telemetry" and self.server.origin_port:
            self.relay()
        else:
            self.send_body(404, b"Unknown proxy path")

    def relay(self):
        observed_headers = {name: self.headers.get(name) for name in HEADERS}
        header_changes, telemetry_changes = self.server.changes
        headers = {**BASELINE, **header_changes}
        telemetry = self.read_telemetry() if self.command == "POST" else None
        forwarded = None if telemetry is None else {**telemetry, **telemetry_changes}
        body = None
        if forwarded is not None:
            body = json.dumps(forwarded).encode()
            headers["Content-Type"] = "application/json"

        port = self.server.origin_port
        connection = (HTTPConnection(HOST, port, timeout=8) if port else
                      HTTPSConnection(PUBLIC_HOST, timeout=8))
        try:
            connection.request(self.command, self.path, body=body, headers=headers)
            response = connection.getresponse()
            payload = response.read(65537)
            if len(payload) > 65536:
                raise ValueError("Upstream payload exceeded 64 KiB")
            content_type = response.getheader("Content-Type", "text/plain")
            self.server.records.put({
                "method": self.command, "path": self.path, "status": response.status,
                "browser_headers": observed_headers,
                "forwarded_headers": {name: headers[name] for name in HEADERS},
                "browser_telemetry": telemetry, "forwarded_telemetry": forwarded,
                "upstream_body_sha256": hashlib.sha256(payload).hexdigest(),
            })
            self.send_body(response.status, payload, content_type if port else "text/plain")
        except (OSError, ValueError) as error:
            self.server.records.put({"error": str(error)})
            self.send_body(502, b"Upstream request failed")
        finally:
            connection.close()


@contextmanager
def serve(handler, **settings):
    with ThreadingHTTPServer((HOST, 0), handler) as server:
        vars(server).update(settings)
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            worker.join()


def capture(chrome, chrome_args, origin_port, case):
    records = queue.Queue()
    with serve(Proxy, origin_port=origin_port, changes=CASES[case], records=records) as port:
        route = "/" if origin_port else PUBLIC_PATH
        with tempfile.TemporaryDirectory() as profile:
            browser = subprocess.run([
                chrome, *chrome_args, "--headless", "--disable-background-networking", "--disable-extensions",
                "--no-first-run", "--window-size=1200,800", f"--user-data-dir={profile}",
                "--dump-dom", f"http://{HOST}:{port}{route}",
            ], capture_output=True, text=True, timeout=40, check=True)
    trace = []
    while not records.empty():
        trace.append(records.get_nowait())
    match = re.search(r"<pre\b[^>]*>(.*?)</pre>", browser.stdout, re.DOTALL)
    if not match or any(record.get("status") != 200 for record in trace):
        raise RuntimeError(f"{case}: browser capture failed: {trace}")
    rendered_text = html.unescape(match.group(1))
    return {"case": case, "displayed": json.loads(rendered_text), "trace": trace}


def validate(samples, public):
    by_case = defaultdict(list)
    for sample in samples:
        by_case[sample["case"]].append(sample["displayed"])
        trace = sample["trace"]
        case = sample["case"]
        assert [row["path"] for row in trace] == ([PUBLIC_PATH] if public else ["/", "/telemetry"])
        header_changes, telemetry_changes = CASES[case]
        assert all(row["forwarded_headers"] == {**BASELINE, **header_changes} for row in trace)
        if not public:
            assert trace[-1]["browser_telemetry"]["viewportWidth"] >= 600
            assert trace[-1]["forwarded_telemetry"] == {
                **trace[-1]["browser_telemetry"], **telemetry_changes,
            }
    for records in by_case.values():
        assert all(record == records[0] for record in records)
    baseline = by_case["baseline"][0]
    expected = ({"user-agent": {"user-agent": "ProfileStudy/Mobile"}} if public else {
        "user-agent": {**baseline, "agent": "mobile"},
        "language": {**baseline, "greeting": "Bonjour"},
        "client-hint": {**baseline, "navigation": "compact"},
        "telemetry": {**baseline, "layout": "narrow"},
    })
    expected_baseline = ({"user-agent": "ProfileStudy/Desktop"} if public else
                         {"greeting": "Hello", "agent": "desktop",
                          "navigation": "expanded", "layout": "wide"})
    assert baseline == expected_baseline
    for case, displayed in expected.items():
        assert by_case[case][0] == displayed
    return {case: {"count": len(records), "displayed": records[0]}
            for case, records in by_case.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chrome", default="google-chrome")
    parser.add_argument("--chrome-arg", action="append", default=[])
    parser.add_argument("--public", action="store_true")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.repeats < 2:
        parser.error("--repeats must be at least 2")
    cases = list(CASES)[:2] if args.public else list(CASES)
    samples = []

    def run(origin_port):
        for repeat in range(args.repeats):
            offset = repeat % len(cases)
            for case in cases[offset:] + cases[:offset]:
                samples.append({"round": repeat + 1, **capture(args.chrome, args.chrome_arg, origin_port, case)})

    if args.public:
        run(None)
    else:
        with serve(Fixture) as origin_port:
            run(origin_port)
    result = {
        "target": f"https://{PUBLIC_HOST}{PUBLIC_PATH}" if args.public else "local fixture",
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "browser": subprocess.check_output([args.chrome, "--version"], text=True).strip(),
        "summary": validate(samples, args.public),
        "samples": samples,
    }
    output = args.output or Path("public-evidence.json" if args.public else "fixture-evidence.json")
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Verified {len(samples)} browser captures. Evidence: {output}")


if __name__ == "__main__":
    main()
