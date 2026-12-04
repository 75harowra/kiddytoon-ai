import json
import re
import html
import time
import urllib.request
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlparse

OUTPUT = Path("airport_output")
SOURCE = OUTPUT / "airport_cases.json"

MAX_SCRIPTS = 5

if not SOURCE.exists():
    raise RuntimeError("Research report not found")

data = json.loads(
    SOURCE.read_text(encoding="utf-8")
)

cases = data.get("cases", [])
scripts = []


def fetch_article(url):
    host = urlparse(url).hostname or ""

    if host not in (
        "www.justice.gov",
        "justice.gov"
    ):
        raise ValueError("Unapproved source")

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "AirportCrimeFiles/3.0"
        }
    )

    with urllib.request.urlopen(
        request, timeout=30
    ) as response:
        page = response.read().decode(
            "utf-8", errors="replace"
        )

    article = re.search(
        r"<article\b[^>]*>(.*?)</article>",
        page,
        re.S | re.I
    )

    if not article:
        raise RuntimeError("Article not found")

    content = article.group(1)

    paragraphs = re.findall(
        r"<p\b[^>]*>(.*?)</p>",
        content,
        re.S | re.I
    )

    results = []

    for paragraph in paragraphs:
        text = re.sub(
            r"<[^>]+>", " ", paragraph
        )

        text = html.unescape(text)
        text = re.sub(r"\s+", " ", text).strip()

        if len(text.split()) >= 20:
            results.append(text)

    return results


for index, case in enumerate(cases, 1):

    if len(scripts) >= MAX_SCRIPTS:
        break

    title = case.get("title", "").strip()
    url = case.get("url", "")
    date = case.get("date", "")

    if not title or not url:
        continue

    try:
        paragraphs = fetch_article(url)

        if len(paragraphs) < 2:
            continue

        scenes = [
            {
                "scene": 1,
                "text": title,
                "visual": "Cinematic airport exterior",
                "illustrative_footage": True
            },
            {
                "scene": 2,
                "text": (
                    "The United States Department "
                    "of Justice published the "
                    "following account."
                ),
                "visual": "Official source document"
            }
        ]

        for paragraph in paragraphs[:6]:

            scenes.append({
                "scene": len(scenes) + 1,
                "text": paragraph,
                "visual": (
                    "Neutral documentary footage "
                    "and official documents"
                ),
                "illustrative_footage": True
            })

        scenes.append({
            "scene": len(scenes) + 1,
            "text": (
                "Criminal allegations must not "
                "be confused with convictions. "
                "This account reflects the "
                "official report at publication."
            ),
            "visual": "Courthouse exterior"
        })

        scenes.append({
            "scene": len(scenes) + 1,
            "text": (
                "Follow Airport Crime Files "
                "for more documented cases."
            ),
            "visual": "Channel logo and source credit"
        })

        words = sum(
            len(scene["text"].split())
            for scene in scenes
        )

        script = {
            "id": index,
            "channel": "Airport Crime Files",
            "version": "3.0",
            "language": "English",
            "title": title,
            "source": url,
            "source_date": date,
            "category": case.get("category", ""),
            "style": "Cinematic true crime documentary",
            "voice": "en-US-GuyNeural",
            "estimated_duration_seconds": int(
                words / 145 * 60
            ),
            "word_count": words,
            "scenes": scenes,
            "fact_review_required": True,
            "footage_verified": False,
            "license_verified": False,
            "approved_for_publish": False
        }

        scripts.append(script)

        path = OUTPUT / f"script_{index}.json"

        path.write_text(
            json.dumps(
                script,
                indent=2,
                ensure_ascii=False
            ),
            encoding="utf-8"
        )

        print(f"CREATED: {title}")

        time.sleep(1)

    except Exception as error:
        print(f"SKIPPED: {title}: {error}")


report = {
    "channel": "Airport Crime Files",
    "version": "3.0",
    "generated_at": datetime.now(
        timezone.utc
    ).isoformat(),
    "total_scripts": len(scripts),
    "scripts": scripts
}

(OUTPUT / "airport_scripts.json").write_text(
    json.dumps(
        report,
        indent=2,
        ensure_ascii=False
    ),
    encoding="utf-8"
)

if not scripts:
    raise RuntimeError("No scripts created")

print(f"Created {len(scripts)} documentary drafts")
print("Manual review required before publishing")
