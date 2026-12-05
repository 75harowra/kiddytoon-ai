
import os
import json
import time
import requests
from pathlib import Path
from datetime import datetime, timezone

VERSION = "2.0 DVIDS Diagnostic"

OUTPUT = Path("airport_output")
OUTPUT.mkdir(exist_ok=True)

API_KEY = os.getenv("DVIDS_API_KEY", "").strip()
API = "https://api.dvidshub.net/search"

QUERIES = [
    "airport drug seizure",
    "airport customs arrest",
    "airport cash seizure",
    "airport narcotics",
    "airport smuggling",
    "airport border protection",
    "airport security",
    "airport terminal",
    "customs inspection"
]

videos = []
seen = set()
errors = []

report = {
    "channel": "Airport Crime Files",
    "version": VERSION,
    "generated_at": datetime.now(
        timezone.utc
    ).isoformat(),
    "connection_verified": False,
    "total_videos": 0,
    "videos": videos,
    "errors": errors,
    "approved_for_publish": False
}

path = OUTPUT / "airport_footage.json"


def save_report():
    report["total_videos"] = len(videos)

    path.write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )


def search(params, label):

    for attempt in range(3):

        try:

            response = requests.get(
                API,
                params={
                    "api_key": API_KEY,
                    **params
                },
                headers={
                    "Accept": "application/json",
                    "User-Agent": "AirportCrimeFiles/2.0"
                },
                timeout=45,
                allow_redirects=False
            )

            status = response.status_code

            print(
                "QUERY:", label,
                "HTTP STATUS:", status,
                flush=True
            )

            if status == 200:

                data = response.json()

                if not isinstance(data, dict):
                    raise ValueError(
                        "Invalid response format"
                    )

                results = data.get("results")

                if not isinstance(results, list):
                    raise ValueError(
                        "Missing results list"
                    )

                report["connection_verified"] = True

                return results

            messages = {
                400: "Invalid search parameters",
                401: "Authentication rejected",
                403: "Access forbidden: check public key or domain restrictions",
                404: "API endpoint not found",
                429: "API rate limit",
                500: "Server error",
                502: "Bad gateway",
                503: "Service temporarily unavailable",
                504: "Gateway timeout"
            }

            message = messages.get(
                status,
                "Unexpected HTTP response"
            )

            errors.append({
                "query": label,
                "status": status,
                "message": message,
                "attempt": attempt + 1
            })

            print("DVIDS ERROR:", message, flush=True)

            save_report()

            if status in (
                429, 500, 502, 503, 504
            ) and attempt < 2:

                time.sleep(10 * (attempt + 1))
                continue

            return None

        except (
            requests.RequestException,
            ValueError
        ) as error:

            errors.append({
                "query": label,
                "error": type(error).__name__,
                "attempt": attempt + 1
            })

            print(
                "CONNECTION ERROR:",
                type(error).__name__,
                flush=True
            )

            save_report()

            if attempt < 2:
                time.sleep(10)

    return None


print("================================")
print("AIRPORT CRIME FILES")
print("VERSION:", VERSION)
print("================================")

if not API_KEY:

    errors.append({
        "message": "Missing DVIDS_API_KEY"
    })

    save_report()

    raise RuntimeError(
        "Missing DVIDS_API_KEY"
    )

print("API KEY PRESENT: YES")

print(
    "PUBLIC KEY PREFIX:",
    "OK" if API_KEY.startswith("key-")
    else "CHECK REQUIRED"
)

print("TESTING BASIC DVIDS CONNECTION")

test = search(
    {
        "q": "airport",
        "max_results": 2
    },
    "connection_test"
)

if test is None:

    save_report()

    raise RuntimeError(
        "DVIDS connection test failed"
    )

print("SUCCESS: DVIDS connection verified")
print("STARTING VIDEO SEARCH")

for query in QUERIES:

    results = search(
        {
            "q": query,
            "type": "video",
            "max_results": 30,
            "sort": "score"
        },
        query
    )

    if results is None:
        continue

    print(
        "RESULTS:",
        len(results),
        flush=True
    )

    for item in results:

        if not isinstance(item, dict):
            continue

        asset_id = item.get("id")
        link = item.get("url")

        if not asset_id or not link:
            continue

        if item.get("type") != "video":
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
            "search_query": query,
            "copyright_policy":
                "https://api.dvidshub.net/docs/copyright",
            "license_verified": False,
            "case_match_verified": False,
            "footage_verified": False,
            "approved_for_publish": False
        })

    save_report()

    time.sleep(1)

save_report()

print("================================")
print("DVIDS CONNECTION: VERIFIED")
print("TOTAL VIDEOS:", len(videos))
print("TOTAL ERRORS:", len(errors))
print("REPORT:", path)
print("MANUAL LICENSE REVIEW REQUIRED")
print("AUTOMATIC PUBLISHING DISABLED")
print("================================")

if not videos:
    raise RuntimeError(
        "Connected successfully but no videos found"
    )

print("SUCCESS: Footage research completed")
