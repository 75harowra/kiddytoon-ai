import json
from pathlib import Path
from datetime import datetime, timezone

OUTPUT = Path("airport_output")
SOURCE = OUTPUT / "airport_cases.json"

if not SOURCE.exists():
    raise RuntimeError("Research report not found")

data = json.loads(
    SOURCE.read_text(encoding="utf-8")
)

cases = data.get("cases", [])

if not cases:
    raise RuntimeError("No airport cases found")

scripts = []

for index, case in enumerate(cases, 1):

    title = case.get("title", "").strip()
    url = case.get("url", "")
    date = case.get("date", "")

    if not title or not url:
        continue

    narration = [
        {
            "scene": 1,
            "text": (
                "Welcome to Airport Crime Files. "
                "Today, we examine a case reported "
                "by the United States Department "
                "of Justice."
            ),
            "visual": "Airport exterior establishing shot"
        },
        {
            "scene": 2,
            "text": title,
            "visual": "Official press release headline"
        },
        {
            "scene": 3,
            "text": (
                "This report is based on an official "
                "public source. Further verification "
                "is required before presenting "
                "the full details."
            ),
            "visual": "Source document and date"
        },
        {
            "scene": 4,
            "text": (
                "An allegation is not a conviction. "
                "Always distinguish criminal charges "
                "from proven court findings."
            ),
            "visual": "Neutral courthouse footage"
        },
        {
            "scene": 5,
            "text": (
                "Follow Airport Crime Files "
                "for more documented investigations."
            ),
            "visual": "Channel logo and source credit"
        }
    ]

    script = {
        "id": index,
        "channel": "Airport Crime Files",
        "language": "English",
        "title": title,
        "source": url,
        "source_date": date,
        "style": "Cinematic documentary",
        "voice": "en-US-GuyNeural",
        "scenes": narration,
        "fact_review_required": True,
        "footage_verified": False,
        "license_verified": False,
        "approved_for_publish": False
    }

    scripts.append(script)

    path = OUTPUT / f"script_{index}.json"

    path.write_text(
        json.dumps(script, indent=2),
        encoding="utf-8"
    )

report = {
    "generated_at": datetime.now(
        timezone.utc
    ).isoformat(),
    "total_scripts": len(scripts),
    "scripts": scripts
}

(OUTPUT / "airport_scripts.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print(f"Created {len(scripts)} draft scripts")
print("Script preparation completed")
print("Manual review required before publishing")
