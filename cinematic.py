
import os
import time
import requests
from pathlib import Path

API_KEY = os.getenv(
    "RUNWAYML_API_SECRET", ""
).strip()

if not API_KEY:
    raise RuntimeError("Missing Runway API key")

BASE = "https://api.dev.runwayml.com/v1"

headers = {
    "Authorization": f"Bearer {API_KEY}",
    "X-Runway-Version": "2024-11-06",
    "Content-Type": "application/json"
}

MODEL = "gen4.5"
DURATION = 5
COST = DURATION * 12

MAX_CREDITS = 60

if COST > MAX_CREDITS:
    raise RuntimeError("Budget limit exceeded")

output = Path("cinematic")
output.mkdir(exist_ok=True)

prompt = (
    "Beautiful cinematic 3D animated children's film. "
    "An adorable fluffy white rabbit named Benny "
    "wearing blue overalls, a cute brown bear cub "
    "named Teddy wearing a green shirt, and a fluffy "
    "orange kitten named Luna wearing a red shirt. "
    "The three friends happily walk together through "
    "an enchanted colorful forest with wildflowers, "
    "butterflies and golden morning sunlight. "
    "Expressive large eyes, joyful smiles, detailed "
    "soft fur, natural body movement, smooth walking "
    "animation, beautiful cinematic lighting, "
    "professional animated movie quality. "
    "Smooth camera tracking shot. "
    "Family friendly, no text, no logos."
)

payload = {
    "model": MODEL,
    "promptText": prompt,
    "ratio": "1280:720",
    "duration": DURATION
}

print("Estimated credits:", COST)

response = requests.post(
    BASE + "/text_to_video",
    headers=headers,
    json=payload,
    timeout=60
)

if not response.ok:
    print(response.text[:1000])
    response.raise_for_status()

task_id = response.json()["id"]

print("TASK CREATED:", task_id)

(output / "task_id.txt").write_text(task_id)

for attempt in range(120):

    time.sleep(10)

    response = requests.get(
        BASE + "/tasks/" + task_id,
        headers=headers,
        timeout=30
    )

    response.raise_for_status()

    task = response.json()
    status = task.get("status")

    print("STATUS:", status)

    if status == "SUCCEEDED":

        video_url = task["output"][0]

        with requests.get(
            video_url,
            stream=True,
            timeout=120
        ) as video:

            video.raise_for_status()

            path = output / "cinematic_test.mp4"

            with path.open("wb") as file:
                for chunk in video.iter_content(
                    chunk_size=1024 * 1024
                ):
                    file.write(chunk)

        print("SUCCESS:", path)
        break

    if status in ["FAILED", "CANCELED"]:
        raise RuntimeError(
            str(task.get("failure", status))
        )

else:
    raise RuntimeError(
        "Timeout. Check existing task before retrying."
    )
