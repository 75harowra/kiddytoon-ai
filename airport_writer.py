import json
import re
from pathlib import Path
from datetime import datetime, timezone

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

for index, case in enumerate(cases, 1):

    if len(scripts) >= MAX_SCRIPTS:
        break

    title = case.get("title", "").strip()
    url = case.get("url", "")
    date = case.get("date", "")
    body = case.get("source_text", "").strip()

    if not title or not url or not body:
        print(f"SKIPPED: {title}")
        continue

    sentences = re.split(
        r"(?<=[.!?])\s+", body
    )

    sentences = [
        s.strip() for s in sentences
        if len(s.split()) >= 8
    ]

    if len(sentences) < 3:
        continue

    scenes = [
        {
            "scene": 1,
            "text": title,
            "visual": "Cinematic airport exterior",
            "illustrative_footage": True
        }
    ]

    scenes.append({
        "scene": 2,
        "text": (
            "According to an official report "
            "from the United States Department "
            "of Justice."
        ),
        "visual": "Official source document"
    })

    selected = sentences[:18]

    for start in range(0, len(selected), 3):

        narration = " ".join(
            selected[start:start + 3]
        )

        scenes.append({
            "scene": len(scenes) + 1,
            "text": narration,
            "visual": (
                "Neutral airport documentary "
                "footage and official documents"
            ),
            "illustrative_footage": True
        })

    scenes.append({
        "scene": len(scenes) + 1,
        "text": (
            "This account reflects the official "
            "report at the time of publication. "
            "Charges alone do not establish guilt."
        ),
        "visual": "Courthouse exterior"
    })

    scenes.append({
        "scene": len(scenes) + 1,
        "text": (
            "Follow Airport Crime Files "
            "for more documented investigations."
        ),
        "visual": "Channel logo and source credit"
    })

    words = sum(
        len(s["text"].split())
        for s in scenes
    )

    script = {
        "id": index,
        "case_id": case.get("case_id"),
        "channel": "Airport Crime Files",
        "version": "3.1",
        "language": "English",
        "title": title,
        "source": url,
        "source_date": date,
        "airport": case.get("airport"),
        "airport_evidence": case.get(
            "airport_evidence"
        ),
        "category": case.get("category"),
        "style": "Cinematic documentary",
        "voice": "en-US-GuyNeural",
        "word_count": words,
        "estimated_duration_seconds": int(
            words / 145 * 60
        ),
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
    print(f"WORDS: {words}")

report = {
    "channel": "Airport Crime Files",
    "version": "3.1",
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

print(f"SUCCESS: Created {len(scripts)} scripts")
print("Manual review required")
print("Automatic publishing disabled")
