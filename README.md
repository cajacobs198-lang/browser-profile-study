# Browser profile study

## Python.org offered different files at the same URL

On December 15, 2026, Chrome opened the [Python downloads page](https://www.python.org/downloads/) 12 times. The primary download followed the operating system in the User-Agent string in **12 of 12 visits**, including all six visits where the browser reported a conflicting platform.

| Windows profile | macOS profile |
| --- | --- |
| [![Windows download panel](windows.jpg)](windows.jpg) | [![macOS download panel](mac.jpg)](mac.jpg) |
| Download Python install manager | Download Python 3.15.3 |
| `python-manager-26.5.msix` | `python-3.15.3-macos11.pkg` |

The Windows panel also offered a standalone installer for Python 3.15.3. The screenshots show the first visit for each matching profile. Click either image to inspect the full viewport.

### What determined the recommendation?

| User-Agent OS | navigator.platform | Primary file type | Visits |
| --- | --- | --- | --- |
| Windows | Win32 | MSIX | 3/3 |
| Windows | MacIntel | MSIX | 3/3 |
| macOS | Win32 | PKG | 3/3 |
| macOS | MacIntel | PKG | 3/3 |

Each visit used a fresh browser context in the same Chrome process, a 1280 × 800 viewport, and the same URL. The order rotated across three rounds. Chrome's DevTools protocol set the User-Agent and platform independently. The script read the visible download panel and link destination from the rendered page without clicking the link.

These are emulated profiles on one machine. Chrome connected directly to Python.org. The User-Agent override affects both the HTTP header and the JavaScript value, so these measurements alone cannot distinguish server-side selection from browser-side selection. The result concerns the primary recommendation at capture time. Available versions can change.

[Inspect all 12 observations](downloads.json) · [Read the capture script](downloads.mjs)

To reproduce, run `node downloads.mjs` with Node.js 22 or newer and Google Chrome installed. Set the CHROME environment variable if the executable has another name. The script replaces downloads.json and the two JPEGs in the current directory.

## Earlier proxy controls

This experiment uses headless Chrome and a programmable loopback reverse proxy to measure what a browser displays after changing one request input at a time.

### Results

| Target | Input changed | Baseline display | Treatment display | Captures per condition |
| --- | --- | --- | --- | --- |
| HTTPBingo | User-Agent | ProfileStudy/Desktop | ProfileStudy/Mobile | 3 |
| Local fixture | User-Agent | desktop | mobile | 3 |
| Local fixture | Accept-Language | Hello | Bonjour | 3 |
| Local fixture | Sec-CH-UA-Mobile | expanded | compact | 3 |
| Local fixture | Browser-reported viewport width | wide | narrow | 3 |

The public target is HTTPBingo’s [documented User-Agent echo endpoint](https://httpbingo.org/). Its result establishes that the public server received the assigned header and returned different text that Chrome displayed. Its behavior is an intentional echo. The fixture defines deterministic server-side rules for all four inputs. These captures provide no evidence about personalization on other websites.

### Reproduce

Requires Python 3.10 or later and a Chromium-based browser with headless mode. The public run also needs access to `https://httpbingo.org`.

```sh
python3 experiment.py
python3 experiment.py --public
```

Use `--chrome` for another executable, `--repeats` for the number of rounds, and `--output` to write to a separate file. The captured runs used Google Chrome 159 in an isolated environment with `--chrome-arg=--no-sandbox` because the installed Chrome sandbox helper was unavailable. The default command keeps Chrome’s sandbox enabled.

### Method and evidence

Chrome opens the loopback proxy in a fresh temporary profile for each capture. Each round rotates the case order. The proxy forwards requests with a fixed set of profile headers and applies one treatment at a time. In the fixture, the page sends its actual viewport width as a JSON POST. The viewport treatment rewrites the payload to 390 pixels while holding Chrome’s actual window size fixed. The proxy reaches the public endpoint over certificate-verified HTTPS. The browser connects to the proxy over loopback HTTP, so no TLS interception or certificate installation is involved.

The program extracts the displayed JSON from Chrome’s rendered DOM, validates stable results across rounds, and checks the exact expected differences. Each capture includes selected incoming and outgoing headers, the before-and-after telemetry payload when present, the HTTP status, and a SHA-256 digest of the upstream response body. The public mode sends only the three study headers and makes six requests by default.

- [Public evidence](public-evidence.json)
- [Fixture evidence](fixture-evidence.json)
- [Experiment source](experiment.py)
