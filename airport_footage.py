
import os
import json
import time
import re
import requests
from pathlib import Path
from datetime import datetime, timezone

VERSION = "3.0 Smart Footage Search"

ROOT = Path("airport_output")
ROOT.mkdir(exist_ok=True)

API_KEY = os.getenv("DVIDS_API_KEY", "").strip()
API = "https://api.dvidshub.net/search"

SCRIPT = ROOT / "script_1.json"
REPORT = ROOT / "airport_footage.json"

MAX_CANDIDATES = 5

SESSION = requests.Session()

FALLBACK_QUERIES = [
    "airport terminal",
    "airport exterior",
    "airport security",
    "airport customs",
    "customs inspection",
    "airport police",
    "airport investigation",
    "airport runway",
    "passenger terminal",
    "airport operations"
]

report = {
    "version": VERSION,
    "channel": "Airport Crime Files Global",
    "episode": 1,
    "generated_at": datetime.now(
        timezone.utc
    ).isoformat(),
    "connection_verified": False,
    "total_videos": 0,
    "videos": [],
    "scenes": [],
    "errors": [],
    "approved_for_publish": False,
    "automatic_publishing": False
}

CACHE = {}
ASSETS = {}
SELECTED = set()


def save_report():

    report["videos"] = list(
        ASSETS.values()
    )

    report["total_videos"] = len(
        ASSETS
    )

    REPORT.write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )


def words(value):

    return set(
        re.findall(
            r"[a-z0-9]+",
            str(value).lower()
        )
    )


def search(query):

    query = str(query).strip()[:100]

    if not query:
        return []

    if query in CACHE:
        return CACHE[query]

    for attempt in range(3):

        try:

            response = SESSION.get(
                API,
                params={
                    "api_key": API_KEY,
                    "q": query,
                    "type": "video",
                    "max_results": 30,
                    "sort": "score"
                },
                headers={
                    "Accept": "application/json",
                    "User-Agent": "AirportCrimeFiles/3.0"
                },
                timeout=45,
                allow_redirects=False
            )

            status = response.status_code

            print(
                "SEARCH:", query,
                "STATUS:", status,
                flush=True
            )

            if status == 200:

                data = response.json()

                results = data.get(
                    "results", []
                )

                if not isinstance(results, list):
                    raise ValueError(
                        "Invalid results"
                    )

                report[
                    "connection_verified"
                ] = True

                CACHE[query] = results

                return results

            report["errors"].append({
                "query": query,
                "status": status,
                "attempt": attempt + 1
            })

            save_report()

            if status in (
                429, 500, 502, 503, 504
            ) and attempt < 2:

                time.sleep(
                    10 * (attempt + 1)
                )

                continue

            return []

        except (
            requests.RequestException,
            ValueError
        ) as error:

            report["errors"].append({
                "query": query,
                "error": type(error).__name__,
                "attempt": attempt + 1
            })

            save_report()

            if attempt < 2:
                time.sleep(10)

    return []


def scene_queries(scene, number):

    queries = []

    for field in [
        "visual_keywords",
        "search_keywords",
        "footage_keywords",
        "visual"
    ]:

        value = scene.get(field, [])

        if isinstance(value, str):
            value = [value]

        if not isinstance(value, list):
            continue

        for query in value:

            if not isinstance(query, str):
                continue

            query = query.strip()

            if not query:
                continue

            if not re.search(
                r"[a-zA-Z]", query
            ):
                continue

            queries.append(query[:100])

    queries = list(
        dict.fromkeys(queries)
    )[:3]

    queries.append(
        FALLBACK_QUERIES[number - 1]
    )

    queries.append(
        "airport terminal"
    )

    return list(
        dict.fromkeys(queries)
    )


def relevance(item, query):

    stop = {
        "the", "and", "for", "with",
        "from", "video", "footage",
        "showing", "scene", "shot"
    }

    requested = words(query) - stop

    title = words(
        item.get("title", "")
    )

    description = words(
        item.get("short_description", "")
    )

    title_match = len(
        requested & title
    )

    description_match = len(
        requested & description
    )

    return (
        title_match * 5
        + description_match * 2
    )


def register(item, query):

    asset_id = item.get("id")
    url = item.get("url")

    if not asset_id or not url:
        return None

    if item.get("type") != "video":
        return None

    if not str(asset_id).startswith(
        "video:"
    ):
        return None

    if not str(url).startswith(
        "https://"
    ):
        return None

    if asset_id not in ASSETS:

        ASSETS[asset_id] = {
            "id": asset_id,
            "title": item.get("title"),
            "source": "DVIDS",
            "url": url,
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
            "illustrative_only": True,
            "license_verified": False,
            "case_match_verified": False,
            "footage_verified": False,
            "approved_for_publish": False
        }

    return asset_id


def main():

    print("AIRPORT CRIME FILES GLOBAL")
    print("VERSION:", VERSION)

    if not API_KEY:

        raise RuntimeError(
            "Missing DVIDS_API_KEY"
        )

    if not SCRIPT.exists():

        raise RuntimeError(
            "Missing script_1.json"
        )

    script = json.loads(
        SCRIPT.read_text(
            encoding="utf-8"
        )
    )

    scenes = script.get(
        "scenes", []
    )

    if len(scenes) != 10:

        raise RuntimeError(
            "Expected exactly 10 scenes"
        )

    numbers = [
        int(scene["scene"])
        for scene in scenes
    ]

    if sorted(numbers) != list(
        range(1, 11)
    ):

        raise RuntimeError(
            "Invalid scene numbering"
        )

    scenes.sort(
        key=lambda s: int(s["scene"])
    )

    report["title"] = script.get(
        "title"
    )

    for scene in scenes:

        number = int(
            scene["scene"]
        )

        print(
            "RESEARCHING SCENE:",
            number,
            flush=True
        )

        queries = scene_queries(
            scene, number
        )

        candidates = {}

        for query in queries:

            results = search(query)

            for item in results:

                if not isinstance(item, dict):
                    continue

                score = relevance(
                    item, query
                )

                if score <= 0:
                    continue

                asset_id = register(
                    item, query
                )

                if not asset_id:
                    continue

                old = candidates.get(
                    asset_id, {}
                )

                if score > old.get(
                    "score", -1
                ):

                    candidates[asset_id] = {
                        "asset_id": asset_id,
                        "score": score,
                        "query": query
                    }

            time.sleep(0.5)

        ranked = sorted(
            candidates.values(),
            key=lambda x: x["score"],
            reverse=True
        )

        available = [
            item for item in ranked
            if item["asset_id"]
            not in SELECTED
        ]

        best = (
            available[0]
            if available
            else None
        )

        if best:

            SELECTED.add(
                best["asset_id"]
            )

        report["scenes"].append({
            "scene": number,
            "queries": queries,
            "recommended_asset": best,
            "candidates":
                available[:MAX_CANDIDATES],
            "review_status": "pending",
            "license_verified": False,
            "approved_for_publish": False
        })

        save_report()

        print(
            "SCENE:", number,
            "CANDIDATES:", len(available),
            "RECOMMENDED:",
            best["asset_id"]
            if best else "NONE",
            flush=True
        )

    report["recommended_scenes"] = sum(
        1 for scene in report["scenes"]
        if scene["recommended_asset"]
    )

    save_report()

    if not report["connection_verified"]:

        raise RuntimeError(
            "DVIDS connection failed"
        )

    print("TOTAL ASSETS:", len(ASSETS))

    print(
        "SCENES WITH FOOTAGE:",
        report["recommended_scenes"],
        "/ 10"
    )

    if report["recommended_scenes"] != 10:

        raise RuntimeError(
            "Insufficient unique footage"
        )

    print("SUCCESS: Footage research completed")
    print("10 UNIQUE RECOMMENDATIONS")
    print("REPORT:", REPORT)
    print("MANUAL LICENSE REVIEW REQUIRED")
    print("AUTOMATIC PUBLISHING DISABLED")


if __name__ == "__main__":
    main()
