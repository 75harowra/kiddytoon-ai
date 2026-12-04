
import json
import re
import time
import html
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

OUTPUT = Path("airport_output")
OUTPUT.mkdir(exist_ok=True)

API = "https://www.justice.gov/api/v1/press_releases.json"

MIN_YEAR = 2024
MAX_CASES = 30
MAX_PAGES = 60

DRUGS = [
    "cocaine",
    "heroin",
    "methamphetamine",
    "fentanyl",
    "narcotics",
    "drug trafficking",
    "drug smuggling",
    "controlled substance",
    "marijuana"
]

MONEY = [
    "currency smuggling",
    "bulk cash",
    "undeclared currency",
    "undeclared cash",
    "money laundering"
]

AIRPORTS = [
    "airport",
    "international airport",
    "air passenger"
]

LEGAL = [
    "arrested",
    "charged",
    "sentenced",
    "convicted",
    "pleaded guilty",
    "seized",
    "indicted"
]

cases = []
seen = set()


def clean(value):
    return html.unescape(
        re.sub(r"<[^>]+>", " ", str(value or ""))
    ).strip()


for page in range(MAX_PAGES):

    url = (
        f"{API}?pagesize=50&page={page}"
        "&sort=date&direction=DESC"
    )

    try:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "AirportCrimeFiles/2.0"
            }
        )

        with urllib.request.urlopen(
            request, timeout=30
        ) as response:
            data = json.load(response)

        results = data.get("results", [])

        if not results:
            break

        for item in results:

            title = clean(item.get("title"))
            body = clean(item.get("body"))
            text = (title + " " + body).lower()

            try:
                date = datetime.fromtimestamp(
                    int(item["date"]),
                    tz=timezone.utc
                )
            except (ValueError, KeyError, TypeError):
                continue

            if date.year < MIN_YEAR:
                continue

            if not any(k in text for k in AIRPORTS):
                continue

            if not any(k in text for k in LEGAL):
                continue

            if any(k in text for k in DRUGS):
                category = "Drug trafficking"

            elif any(k in text for k in MONEY):
                category = "Currency and financial crime"

            else:
                continue

            link = item.get("url", "")

            if not link or link in seen:
                continue

            seen.add(link)

            cases.append({
                "title": title,
                "category": category,
                "date": date.strftime("%Y-%m-%d"),
                "source": "US Department of Justice",
                "url": link,
                "footage_verified": False,
                "license_verified": False,
                "fact_review_required": True,
                "approved_for_publish": False
            })

            print(f"FOUND: {title}")

            if len(cases) >= MAX_CASES:
                break

        if len(cases) >= MAX_CASES:
            break

        time.sleep(0.5)

    except Exception as error:
        print(f"Research error: {error}")
        break

report = {
    "channel": "Airport Crime Files",
    "version": "2.0",
    "generated_at": datetime.now(
        timezone.utc
    ).isoformat(),
    "total_cases": len(cases),
    "cases": cases
}

path = OUTPUT / "airport_cases.json"

path.write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print(f"Found {len(cases)} recent candidate cases")

if not cases:
    raise RuntimeError("No matching cases found")

print("Research completed")
print("Footage and license verification required")
