
import os
import json
import random
import requests
from datetime import datetime, timezone
from pathlib import Path

config = json.loads(
    Path("config.json").read_text(encoding="utf-8")
)

characters = json.loads(
    Path("characters.json").read_text(encoding="utf-8")
)

api_key = os.getenv("GROQ_API_KEY", "").strip()

if not api_key:
    raise RuntimeError("Missing GROQ_API_KEY")

BASE = "https://api.groq.com/openai/v1"

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json"
}

theme = random.choice(config["themes"])

prompt = f"""
You are a professional cinematic screenwriter
for TeenVerse AI.

Create an original animated cinematic Short.

Audience: Ages 12-16.
Language: English.
Theme: {theme}
Duration: 45 seconds.
Format: Vertical 9:16.
Style: Cinematic realistic 3D animation.

Characters:
{json.dumps(characters)}

REQUIREMENTS:

- Exactly 9 scenes.
- Each scene lasts 5 seconds.
- Total spoken words: 75-90.
- Powerful hook in the first scene.
- Exciting action and mystery.
- Natural character movement.
- Consistent character faces and clothing.
- Detailed cinematic environments.
- Dynamic camera movements.
- Dramatic lighting.
- Unexpected ending or cliffhanger.
- No graphic violence.
- Original characters and story.
- No copyrighted franchises.
- No long introduction.

Every scene must describe character movement,
environment, camera movement and lighting.

Return valid JSON only:

{{
  "title": "Exciting short title",
  "description": "YouTube description",
  "theme": "{theme}",
  "duration": 45,
  "scenes": [
    {{
      "scene": 1,
      "duration": 5,
      "background": "Environment",
      "characters": ["Alex", "Maya"],
      "visual": "Detailed cinematic visual description",
      "action": "Natural character movement",
      "camera": "Dynamic camera movement",
      "lighting": "Cinematic lighting",
      "sound_effects": "Environmental sound effects",
      "dialogue": [
        {{
          "speaker": "Alex",
          "text": "Short exciting dialogue"
        }}
      ]
    }}
  ],
  "short_title": "Short title",
  "short_script": "Complete spoken script",
  "hashtags": [
    "#TeenVerseAI",
    "#Shorts",
    "#Animation",
    "#Adventure"
  ]
}}
"""

response = requests.get(
    BASE + "/models",
    headers=headers,
    timeout=30
)

response.raise_for_status()

available = [
    item["id"]
    for item in response.json()["data"]
    if item.get("active", True)
]

preferred = [
    "llama-3.3-70b-versatile",
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "llama-3.1-8b-instant",
    "qwen/qwen3-32b"
]

models = [
    model for model in preferred
    if model in available
]

if not models:
    raise RuntimeError("No compatible Groq model found")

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
                            "You are a professional cinematic "
                            "screenwriter. Return valid JSON only."
                        )
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                "temperature": 0.8,
                "max_completion_tokens": 6000,
                "response_format": {
                    "type": "json_object"
                }
            },
            timeout=120
        )

        response.raise_for_status()

        content = response.json()[
            "choices"
        ][0]["message"]["content"]

        candidate = json.loads(content)

        scenes = candidate.get("scenes", [])

        if len(scenes) != 9:
            continue

        if not candidate.get("title"):
            continue

        if not candidate.get("description"):
            continue

        allowed = {
            c["name"] for c in characters["characters"]
        }

        valid = True
        words = []

        for index, scene in enumerate(scenes, 1):

            scene["scene"] = index
            scene["duration"] = 5

            if not scene.get("visual"):
                valid = False
                break

            if not set(scene.get("characters", [])).issubset(allowed):
                valid = False
                break

            for line in scene.get("dialogue", []):

                if line.get("speaker") not in allowed | {"Narrator"}:
                    valid = False
                    break

                words.append(line.get("text", ""))

        script = " ".join(words)

        if not valid:
            continue

        if not 75 <= len(script.split()) <= 90:
            continue

        candidate["short_script"] = script
        candidate["duration"] = 45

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
story.setdefault("short_title", story["title"])

Path("episodes").mkdir(exist_ok=True)

Path("episodes/episode.json").write_text(
    json.dumps(
        story,
        indent=2,
        ensure_ascii=False
    ),
    encoding="utf-8"
)

print("SUCCESS: TeenVerse AI story generated")
print("TITLE:", story["title"])
print("SCENES:", len(story["scenes"]))
print("TARGET DURATION: 45 seconds")
