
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

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise RuntimeError("Missing GROQ_API_KEY")

theme = random.choice(config["themes"])

episode_id = datetime.now(timezone.utc).strftime(
    "%Y%m%d-%H%M%S"
)

prompt = f"""
Create an original English cartoon episode
for children aged 3 to 8.

Channel: KiddyToon Adventures
Theme: {theme}
Characters: {json.dumps(characters)}

Requirements:
- Friendly and educational story.
- Simple English vocabulary.
- Positive and happy ending.
- No violence or frightening content.
- No copyrighted characters.
- Around 400 to 500 spoken words.
- Create 12 scenes.
- Include dialogue and narration.
- Keep character appearances consistent.
- Include a short educational message.
- Create a 45-second short version.

Return only a valid JSON object with this structure:

{{
  "title": "Episode title",
  "description": "Episode description",
  "theme": "{theme}",
  "scenes": [
    {{
      "scene": 1,
      "background": "forest",
      "characters": ["Benny", "Teddy"],
      "visual": "Description of the scene",
      "dialogue": [
        {{
          "speaker": "Narrator",
          "text": "Once upon a time..."
        }}
      ]
    }}
  ],
  "short_title": "Short title",
  "short_script": "Short story narration",
  "moral": "Educational message"
}}
"""

response = requests.post(
    "https://api.groq.com/openai/v1/chat/completions",
    headers={
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    },
    json={
        "model": "llama-3.3-70b-versatile",
        "messages": [
            {
                "role": "system",
                "content": (
                    "You write safe, original and "
                    "educational stories for children. "
                    "Return valid JSON only."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "temperature": 0.8,
        "max_tokens": 4000,
        "response_format": {
            "type": "json_object"
        }
    },
    timeout=120
)

response.raise_for_status()

result = response.json()

story = json.loads(
    result["choices"][0]["message"]["content"]
)

story["episode_id"] = episode_id

if not story.get("scenes"):
    raise RuntimeError("No scenes generated")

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
print("THEME:", theme)
print("SCENES:", len(story["scenes"]))
