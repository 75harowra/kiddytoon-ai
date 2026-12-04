import os
import json
import urllib.request
import urllib.parse
from pathlib import Path
from datetime import datetime, timezone

OUTPUT = Path("airport_output")
OUTPUT.mkdir(exist_ok=True)

API_KEY = os.getenv("DVIDS_API_KEY", "").strip()

if not API_KEY:
    raise RuntimeError("Missing DVIDS_API_KEY")

API = "https://api.dvidshub.net/search"

QUERIES = [
    "airport drug seizure",
    "airport customs arrest",
    "airport cash seizure",
    "airport narcotics",
    "airport smuggling",
    "airport border protection"
]

videos = []
seen = set()

for query in QUERIES:
    params = urllib.parse.urlencode({
        "api_key": API_KEY,
        "q": query,
        "type": "video",
        "max_results": 30,
        "sort": "score",
        "short_description_length": 300
    })

    try:
        request = urllib.request.Request(
            f"{API}?{params}",
            headers={
                "User-Agent": "AirportCrimeFiles/1.0"
            }
        )

        with urllib.request.urlopen(
            request, timeout=30
        ) as response:
            data = json.load(response)

    except Exception as error:
        print(f"Search failed: {type(error).__name__}")
        continue

    for item in data.get("results", []):
        asset_id = item.get("id")
        link = item.get("url")

        if not asset_id or not link:
            continue

        if asset_id in seen:
            continue

        seen.add(asset_id)

        videos.append({
            "id": asset_id,
            "title": item.get("title"),
            "source": "DVIDS",
            "url": link,
            "date": item.get("date"),
            "duration": item.get("duration"),
            "description": item.get(
                "short_description"
            ),
            "credit": item.get("credit"),
            "agency": item.get("unit_name"),
            "thumbnail": item.get("thumbnail"),
            "copyright_policy":
                "https://api.dvidshub.net/docs/copyright",
            "license_verified": False,
            "case_match_verified": False,
            "footage_verified": False,
            "approved_for_publish": False
        })

report = {
    "channel": "Airport Crime Files",
    "generated_at": datetime.now(
        timezone.utc
    ).isoformat(),
    "total_videos": len(videos),
    "videos": videos
}

path = OUTPUT / "airport_footage.json"

path.write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print(f"Found {len(videos)} candidate videos")

if not videos:
    raise RuntimeError("No footage found")

print("Footage research completed")
print("Manual license verification required")
