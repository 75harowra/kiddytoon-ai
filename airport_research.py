import json
import re
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

OUTPUT = Path("airport_output")
OUTPUT.mkdir(exist_ok=True)

API = "https://www.justice.gov/api/v1/press_releases.json"

KEYWORDS = [
    "smuggling",
    "cocaine",
    "narcotics",
    "drug trafficking",
    "currency",
    "cash",
    "money laundering"
]

cases = []
seen = set()

for page in range(10):
    try:
        url = f"{API}?pagesize=50&page={page}"

        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "AirportCrimeFiles/1.0"
            }
        )

        with urllib.request.urlopen(
            request, timeout=30
        ) as response:
            data = json.load(response)

        for item in data.get("results", []):
            title = item.get("title", "")
            body = item.get("body", "") or ""

            body = re.sub(r"<[^>]+>", " ", body)

            text = (title + " " + body).lower()

            if "airport" not in text:
                continue

            if not any(k in text for k in KEYWORDS):
                continue

            link = item.get("url", "")

            if not link or link in seen:
                continue

            seen.add(link)

            cases.append({
                "title": title,
                "source": "US Department of Justice",
                "url": link,
                "date": item.get("date"),
                "fact_review_required": True,
                "footage_verified": False,
                "license_verified": False,
                "approved_for_publish": False
            })

        if len(cases) >= 20:
            break

    except Exception as error:
        print(f"Research error: {error}")
        break

report = {
    "channel": "Airport Crime Files",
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

print(f"Found {len(cases)} candidate cases")

if not cases:
    raise RuntimeError(
        "No cases found. Check source connection."
    )

print("Research completed")
print("Manual verification required")
