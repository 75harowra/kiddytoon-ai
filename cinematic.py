
import os
import json
import time
import requests
from pathlib import Path

config = json.loads(
    Path("config.json").read_text(encoding="utf-8")
)

characters = json.loads(
    Path("characters.json").read_text(encoding="utf-8")
)

story = json.loads(
    Path("episodes/episode.json").read_text(
        encoding="utf-8"
    )
)

API_KEY = os.getenv("WAVESPEED_API_KEY", "").strip()

if not API_KEY:
    raise RuntimeError("Missing WAVESPEED_API_KEY")

BASE = "https://api.wavespeed.ai/api/v3"

MODEL = "wavespeed-ai/wan-2.2/t2v-480p"

headers = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json"
}

# Safety: one paid scene per test
MAX_SCENES = 1
MAX_TEST_COST_USD = 0.15

DURATION = 5
SIZE = "480*832"
SCENE_COST = 0.15

output = Path("cinematic")
output.mkdir(exist_ok=True)

character_map = {
    c["name"]: c
    for c in characters["characters"]
}

NEGATIVE_PROMPT = (
    "Blurry, low quality, distorted faces, "
    "extra limbs, unnatural movement, "
    "flickering, inconsistent clothing, "
    "text, watermarks, logos"
)


def build_prompt(scene):

    descriptions = []

    for name in scene.get("characters", []):

        character = character_map.get(name)

        if character:
            descriptions.append(
                f"{name}, "
                f"age {character['age']}, "
                f"{character['appearance']}, "
                f"wearing {character['outfit']}"
            )

    return (
        "Professional cinematic realistic "
        "3D animated adventure film. "
        + "Characters: "
        + "; ".join(descriptions)
        + ". Environment: "
        + scene.get("background", "")
        + ". Visual: "
        + scene.get("visual", "")
        + ". Action: "
        + scene.get("action", "")
        + ". Camera: "
        + scene.get("camera", "")
        + ". Lighting: "
        + scene.get("lighting", "")
        + ". Natural body movement, "
        "consistent character appearance, "
        "detailed textures, cinematic lighting, "
        "vertical composition, no text, no logos."
    )


def generate_scene(scene, index):

    path = output / f"scene_{index:02d}.mp4"

    task_file = output / f"task_{index:02d}.json"

    episode_id = story["episode_id"]

    if task_file.exists():

        saved = json.loads(
            task_file.read_text(encoding="utf-8")
        )

        if saved.get("episode_id") != episode_id:
            raise RuntimeError(
                "Previous task exists. Review before retrying."
            )

        if path.exists() and path.stat().st_size > 0:
            print("SCENE ALREADY EXISTS:", path)
            return path

        task_id = saved.get("task_id")

        if not task_id:
            raise RuntimeError(
                "Previous submission uncertain. "
                "Check WaveSpeed history before retrying."
            )

    else:

        payload = {
            "prompt": build_prompt(scene),
            "negative_prompt": NEGATIVE_PROMPT,
            "size": SIZE,
            "duration": DURATION,
            "seed": -1
        }

        task_file.write_text(
            json.dumps({
                "episode_id": episode_id,
                "task_id": None
            }),
            encoding="utf-8"
        )

        print("GENERATING SCENE:", index)
        print("ESTIMATED COST: $0.15")

        response = requests.post(
            f"{BASE}/{MODEL}",
            headers=headers,
            json=payload,
            timeout=60
        )

        response.raise_for_status()

        body = response.json()
        task = body.get("data", body)

        task_id = task.get("id")

        if not task_id:
            raise RuntimeError("Missing task ID")

        task_file.write_text(
            json.dumps({
                "episode_id": episode_id,
                "task_id": task_id
            }),
            encoding="utf-8"
        )

    print("TASK ID:", task_id)

    for attempt in range(120):

        time.sleep(5)

        response = requests.get(
            f"{BASE}/predictions/{task_id}/result",
            headers=headers,
            timeout=30
        )

        response.raise_for_status()

        body = response.json()
        task = body.get("data", body)

        status = task.get("status")

        print("STATUS:", status, flush=True)

        if status == "completed":

            urls = task.get("outputs", [])

            if not urls:
                raise RuntimeError("No video output")

            temporary = path.with_suffix(".part")

            with requests.get(
                urls[0],
                stream=True,
                timeout=120
            ) as video:

                video.raise_for_status()

                with temporary.open("wb") as file:

                    for chunk in video.iter_content(
                        chunk_size=1024 * 1024
                    ):
                        if chunk:
                            file.write(chunk)

            if temporary.stat().st_size == 0:
                raise RuntimeError("Empty video")

            temporary.replace(path)

            print("SCENE READY:", path)

            return path

        if status in {
            "failed",
            "cancelled",
            "canceled",
            "timeout",
            "deleted"
        }:
            raise RuntimeError(
                f"Generation ended: {status}"
            )

    raise RuntimeError(
        "Timeout. Check existing task before retrying."
    )


def main():

    if os.getenv("ALLOW_PAID_GENERATION") != "true":
        raise RuntimeError(
            "Paid generation is disabled"
        )

    if config.get("video_model") != MODEL:
        raise RuntimeError("Unexpected video model")

    if MAX_SCENES * SCENE_COST > MAX_TEST_COST_USD:
        raise RuntimeError("Test budget exceeded")

    scenes = story.get("scenes", [])[:MAX_SCENES]

    if not scenes:
        raise RuntimeError("No scenes found")

    for index, scene in enumerate(scenes, 1):

        generate_scene(scene, index)

    print("TEENVERSE CINEMATIC TEST COMPLETE")


if __name__ == "__main__":
    main()
