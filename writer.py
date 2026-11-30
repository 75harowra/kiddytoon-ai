
import os
import json
import random
import requests
from datetime import datetime, timezone
from pathlib import Path

config = json.loads(
    Path("config.json").read_text(
        encoding="utf-8"
    )
)

characters = json.loads(
    Path("characters.json").read_text(
        encoding="utf-8"
    )
)

api_key = os.getenv(
    "GROQ_API_KEY", ""
).strip()

if not api_key:
    raise RuntimeError("Missing GROQ_API_KEY")

BASE = "https://api.groq.com/openai/v1"

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json"
}

theme = random.choice(config["themes"])

prompt = f"""
Create an original English cartoon story
for children aged 3 to 8.

Channel: KiddyToon Adventures
Theme: {theme}
Characters: {json.dumps(characters)}

Create 12 scenes with 400-500 spoken words.
Use simple English and a happy ending.
No violence or frightening content.
Use only original characters.

Return valid JSON with this structure:

{{
  "title": "Episode title",
  "description": "Episode description",
  "theme": "{theme}",
  "scenes": [
    {{
      "scene": 1,
      "background": "forest",
      "characters": ["Benny", "Teddy"],
      "visual": "Scene description",
      "dialogue": [
        {{
          "speaker": "Narrator",
          "text": "Once upon a time..."
        }}
      ]
    }}
  ],
  "short_title": "Short title",
  "short_script": "45 second narration",
  "moral": "Educational message"
}}
"""

response = requests.get(
    BASE + "/models",
    headers=headers,
    timeout=30
)

if not response.ok:
    print("GROQ ERROR:", response.text[:800])
    response.raise_for_status()

available = [
    item["id"]
    for item in response.json()["data"]
    if item.get("active", True)
]

preferred = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
    "qwen/qwen3-32b"
]

models = [
    model for model in preferred
    if model in available
]

if not models:
    raise RuntimeError(
        "No compatible model found: "
        + str(available)
    )

story = None

for model in models:

    print("TRYING MODEL:", model)

    try:

        response = requests.post(
            BASE + "/chat/completions",
            headers=headers,
            json={
                "model": model,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Write safe educational "
                            "children stories. "
                            "Return valid JSON only."
                        )
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                "temperature": 0.7,
                "max_completion_tokens": 6000,
                "response_format": {
                    "type": "json_object"
                }
            },
            timeout=120
        )

        if not response.ok:
            print(
                "MODEL ERROR:",
                response.status_code,
                response.text[:800]
            )
            continue

        content = response.json()[
            "choices"
        ][0]["message"]["content"]

        candidate = json.loads(content)

        if not candidate.get("scenes"):
            continue

        if not candidate.get("title"):
            continue

        if not candidate.get("description"):
            continue

        story = candidate

        print("MODEL SUCCESS:", model)

        break

    except Exception as error:

        print("ERROR:", str(error))

if story is None:
    raise RuntimeError(
        "All compatible Groq models failed"
    )

story["episode_id"] = datetime.now(
    timezone.utc
).strftime("%Y%m%d-%H%M%S")

story.setdefault("theme", theme)

Path("episodes").mkdir(exist_ok=True)

Path("episodes/episode.json").write_text(
    json.dumps(
        story,
        indent=2,
        ensure_ascii=False
    ),
    encoding="utf-8"
)

print("SUCCESS: Story generated")
print("TITLE:", story["title"])
print("SCENES:", len(story["scenes"]))
