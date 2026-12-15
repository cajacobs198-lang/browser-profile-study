# Browser profile study

This experiment uses headless Chrome and a programmable loopback reverse proxy to measure what a browser displays after changing one request input at a time.

## Results

| Target | Input changed | Baseline display | Treatment display | Captures per condition |
| --- | --- | --- | --- | --- |
| HTTPBingo | User-Agent | ProfileStudy/Desktop | ProfileStudy/Mobile | 3 |
| Local fixture | User-Agent | desktop | mobile | 3 |
| Local fixture | Accept-Language | Hello | Bonjour | 3 |
| Local fixture | Sec-CH-UA-Mobile | expanded | compact | 3 |
| Local fixture | Browser-reported viewport width | wide | narrow | 3 |

The public target is HTTPBingo’s [documented User-Agent echo endpoint](https://httpbingo.org/). Its result establishes that the public server received the assigned header and returned different text that Chrome displayed. Its behavior is an intentional echo. The fixture defines deterministic server-side rules for all four inputs. These captures provide no evidence about personalization on other websites.

## Reproduce

Requires Python 3.10 or later and a Chromium-based browser with headless mode. The public run also needs access to `https://httpbingo.org`.

```sh
python3 experiment.py
python3 experiment.py --public
```

Use `--chrome` for another executable, `--repeats` for the number of rounds, and `--output` to write to a separate file. The captured runs used Google Chrome 159 in an isolated environment with `--chrome-arg=--no-sandbox` because the installed Chrome sandbox helper was unavailable. The default command keeps Chrome’s sandbox enabled.

## Method and evidence

Chrome opens the loopback proxy in a fresh temporary profile for each capture. Each round rotates the case order. The proxy forwards requests with a fixed set of profile headers and applies one treatment at a time. In the fixture, the page sends its actual viewport width as a JSON POST. The viewport treatment rewrites the payload to 390 pixels while holding Chrome’s actual window size fixed. The proxy reaches the public endpoint over certificate-verified HTTPS. The browser connects to the proxy over loopback HTTP, so no TLS interception or certificate installation is involved.

The program extracts the displayed JSON from Chrome’s rendered DOM, validates stable results across rounds, and checks the exact expected differences. Each capture includes selected incoming and outgoing headers, the before-and-after telemetry payload when present, the HTTP status, and a SHA-256 digest of the upstream response body. The public mode sends only the three study headers and makes six requests by default.

- [Public evidence](public-evidence.json)
- [Fixture evidence](fixture-evidence.json)
- [Experiment source](experiment.py)
