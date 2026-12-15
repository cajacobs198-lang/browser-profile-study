# New York hotel prices on desktop and mobile

[All eight rates](../README.md#all-eight-comparisons) · [Price data](observations.csv) · [Captured room text](captures.json) · [Reproduction instructions](#reproduce-the-results)

For each pair, compare the **same rate name** and the bold one-night quote. The screenshots show the room section at the original screen size. Open either image for the full resolution. Some rate cards extend beyond the mobile viewport. The saved room text includes those prices.

## Life Hotel New York · Classic Queen

Both Saver quotes require online payment and are nonrefundable. Mobile also offered discounts on the Flexible and Flexible + Breakfast plans.

### Round 1 · Desktop visited first

| Desktop · Saver · $203 | Mobile · Saver · $186 |
| --- | --- |
| [<img src="evidence/life-1-desktop.jpg" width="680" alt="Life Hotel New York · Classic Queen, desktop Saver $203, round 1">](evidence/life-1-desktop.jpg) | [<img src="evidence/life-1-mobile.jpg" width="184" alt="Life Hotel New York · Classic Queen, mobile Saver $186, round 1">](evidence/life-1-mobile.jpg) |

### Round 2 · Mobile visited first

| Desktop · Saver · $203 | Mobile · Saver · $186 |
| --- | --- |
| [<img src="evidence/life-2-desktop.jpg" width="680" alt="Life Hotel New York · Classic Queen, desktop Saver $203, round 2">](evidence/life-2-desktop.jpg) | [<img src="evidence/life-2-mobile.jpg" width="184" alt="Life Hotel New York · Classic Queen, mobile Saver $186, round 2">](evidence/life-2-mobile.jpg) |

## Pod Times Square · Bunk Pod

Both profiles showed the same discount from $125 to $115. The crossed-out price alone tells us nothing about a mobile advantage.

### Round 1 · Desktop visited first

| Desktop · Saver · $115 | Mobile · Saver · $115 |
| --- | --- |
| [<img src="evidence/pod-1-desktop.jpg" width="680" alt="Pod Times Square · Bunk Pod, desktop Saver $115, round 1">](evidence/pod-1-desktop.jpg) | [<img src="evidence/pod-1-mobile.jpg" width="184" alt="Pod Times Square · Bunk Pod, mobile Saver $115, round 1">](evidence/pod-1-mobile.jpg) |

### Round 2 · Mobile visited first

| Desktop · Saver · $115 | Mobile · Saver · $115 |
| --- | --- |
| [<img src="evidence/pod-2-desktop.jpg" width="680" alt="Pod Times Square · Bunk Pod, desktop Saver $115, round 2">](evidence/pod-2-desktop.jpg) | [<img src="evidence/pod-2-mobile.jpg" width="184" alt="Pod Times Square · Bunk Pod, mobile Saver $115, round 2">](evidence/pod-2-mobile.jpg) |

## The Jewel Hotel · Premier Room

Find Flexible in the third desktop row and the first mobile card. Both allow free cancellation before February 8 and payment at the property. Flexible + Extras is a separate offer.

### Round 1 · Desktop visited first

| Desktop · Flexible · $244 | Mobile · Flexible · $222 |
| --- | --- |
| [<img src="evidence/jewel-1-desktop.jpg" width="680" alt="The Jewel Hotel · Premier Room, desktop Flexible $244, round 1">](evidence/jewel-1-desktop.jpg) | [<img src="evidence/jewel-1-mobile.jpg" width="184" alt="The Jewel Hotel · Premier Room, mobile Flexible $222, round 1">](evidence/jewel-1-mobile.jpg) |

### Round 2 · Mobile visited first

| Desktop · Flexible · $244 | Mobile · Flexible · $222 |
| --- | --- |
| [<img src="evidence/jewel-2-desktop.jpg" width="680" alt="The Jewel Hotel · Premier Room, desktop Flexible $244, round 2">](evidence/jewel-2-desktop.jpg) | [<img src="evidence/jewel-2-mobile.jpg" width="184" alt="The Jewel Hotel · Premier Room, mobile Flexible $222, round 2">](evidence/jewel-2-mobile.jpg) |

## Reproduce the results

Run the commands from the repository root. The offline analysis uses Python 3.10+ and its standard library. It reads [the saved room sections](captures.json), checks cancellation and payment terms, prints each comparison, and regenerates [observations.csv](observations.csv).

```sh
python3 hotels/analyze.py
git diff -- hotels/observations.csv
```

An empty diff confirms that the regenerated CSV matches the published one. Each row represents one rate on one profile in one round. The screenshot path is relative to this directory. To check a row, find its screenshot filename without the extension in the JSON, then look for the rate name and the current price. Savings equal the desktop price minus the mobile price, divided by the desktop price for percentages.

### Repeat the live capture

The [capture script](capture.mjs) uses Node.js 22+ and Chrome. Set the CHROME environment variable if the executable differs from `google-chrome`. Choose a fresh output directory for each run.

```sh
node hotels/capture.mjs my-run
python3 hotels/analyze.py my-run
```

The script opens the three public listings in Chrome with the dates and occupancy from this study. It uses a fresh context per visit and saves the room section and screenshot before closing it. Live prices, availability, room order and page layouts can change. The capture and [analysis](analyze.py) target the original dates and English rate labels. Use the offline steps after the stay date passes.

### Experiment design

| Setting | Desktop | Mobile |
| --- | --- | --- |
| Emulated device | Windows PC | Android Pixel 7 |
| Browser platform | Win32 | Linux armv8l |
| Viewport | 1440 × 1050 | 390 × 1050 |
| Visit order | First in round 1 | First in round 2 |

Chrome 159 ran both profiles on the same machine on December 15, 2026. The browser connected directly to Booking.com. Each guest search requested one room for two adults and zero children in USD. A navigation timeout interrupted round two. We repeated the full second round and used the completed run. The public capture script runs both rounds and retains only the relevant room sections from the page text.

The study compares displayed offers before separately listed taxes. It covers one night at three selected hotels. Repeated visits check consistency over a few minutes. They provide no estimate of longer-term price trends.
