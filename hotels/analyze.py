"""Extract comparable rate plans from the saved Booking.com room sections."""
import csv
import json
import re
import sys
from pathlib import Path

HOTELS = {
    "life": ("Life Hotel New York", ["Saver", "Flexible", "Flexible + Breakfast"]),
    "pod": ("Pod Times Square", ["Saver", "Flexible"]),
    "jewel": ("The Jewel Hotel", ["Saver + Extras", "Flexible", "Flexible + Extras"]),
}


def extract(text, profile, plan):
    # Desktop lists the price before the policy. Mobile puts it below the policy.
    before, after = text.split("\n" + plan + "\n", 1)
    if profile == "desktop":
        block = before[before.rindex(" per night\n$"):] + "\n" + after.split("\n\t")[0]
    else:
        block = after.split("\nReserve")[0]
    if "Sleeps: 1 - 1 guests" in block:
        raise ValueError("Single-occupancy offer")
    if "Breakfast" in plan and "breakfast included" not in block.lower():
        raise ValueError("Missing breakfast terms")

    def field(pattern):
        hits = re.findall(pattern, block)
        if len(hits) != 1:
            raise ValueError(f"Expected one match for {pattern} in {block}")
        return hits[0]

    return {
        "usd_before_tax": int(field(r"(?:Price|Current price) \$(\d+)(?=\n)")),
        "mobile_label": "Mobile-only price" in block,
        "cancellation": field(r"Non-refundable|Free cancellation before February \d+, 2027"),
        "payment": field(r"Pay online|Pay nothing until February \d+, 2027|No prepayment needed – pay at the property"),
    }


def analyze(folder):
    captures = json.loads((folder / "captures.json").read_text(encoding="utf-8"))
    rows = []
    for key, (hotel, plans) in HOTELS.items():
        for number in (1, 2):
            for profile in ("desktop", "mobile"):
                name = f"{key}-{number}-{profile}"
                capture = captures[name]
                screenshot = f"evidence/{name}.jpg"
                if not (folder / screenshot).is_file():
                    raise FileNotFoundError(screenshot)
                for plan in plans:
                    rows.append({
                        "hotel": hotel, "room": capture["room"], "rate": plan,
                        "round": number, "profile": profile,
                        **extract(capture["text"], profile, plan),
                        "checkin": "2027-02-09", "checkout": "2027-02-10", "adults": 2,
                        "captured_utc": capture["time"], "url": capture["address"],
                        "browser": capture["product"], "user_agent": capture["userAgent"],
                        "screenshot": screenshot,
                    })
        for plan in plans:
            group = [row for row in rows if row["hotel"] == hotel and row["rate"] == plan]
            terms = {(r["room"], r["cancellation"], r["payment"]) for r in group}
            if len(terms) != 1:
                raise ValueError(f"Terms changed for {hotel} / {plan}")
            for desktop, mobile in (group[:2], group[2:]):
                d, m = desktop["usd_before_tax"], mobile["usd_before_tax"]
                print(f"{hotel} / {plan} / round {desktop['round']}  "
                      f"desktop ${d}  mobile ${m}  savings {(d-m)/d:.1%}")
    with (folder / "observations.csv").open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    analyze(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent)
