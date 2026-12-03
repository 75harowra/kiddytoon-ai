
import os
import json
import time
import subprocess
import requests
from decimal import Decimal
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

BASE = "https://api.wavespeed.ai/api/v3"
MODEL = "wavespeed-ai/wan-2.2/t2v-480p"

MAX_SCENES = 9
DURATION = 5
SIZE = "480*832"

SCENE_COST = Decimal("0.15")
MAX_VIDEO_COST = Decimal("1.35")

headers = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json"
}

output = Path("cinematic")
output.mkdir(exist_ok=True)

character_map = {
    c["name"]: c
    for c in characters["characters"]
}

NEGATIVE_PROMPT = (
    "Blurry, low quality, distorted faces, "
    "extra fingers, extra limbs, unnatural motion, "
    "flickering, inconsistent faces, "
    "inconsistent clothing, bad anatomy, "
    "text, subtitles, watermarks, logos"
)


def save_json(path, data):

    temporary = path.with_suffix(".tmp")

    temporary.write_text(
        json.dumps(data, indent=2),
        encoding="utf-8"
    )

    temporary.replace(path)


def build_prompt(scene):

    descriptions = []

    for name in scene.get("characters", []):

        if name not in character_map:
            raise RuntimeError(
                f"Unknown character: {name}"
            )

        character = character_map[name]

        descriptions.append(
            f"{name}, "
            f"{character['age']} years old, "
            f"{character['appearance']}, "
            f"wearing {character['outfit']}"
        )

    return (
        "High quality cinematic realistic "
        "3D animated science fiction adventure. "
        "Professional film composition. "
        "Detailed realistic textures. "
        "Natural body movement. "
        "Expressive character faces. "
        "Consistent faces and clothing. "
        "Smooth cinematic camera movement. "
        "Vertical 9:16 composition. "
        "Characters: "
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
        + ". No text, no logos, no watermarks."
    )


def validate_video(path):

    if not path.exists():
        raise RuntimeError("Video file missing")

    if path.stat().st_size == 0:
        raise RuntimeError("Empty video file")

    result = subprocess.check_output([
        "ffprobe",
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=codec_type",
        "-of", "csv=p=0",
        str(path)
    ])

    if "video" not in result.decode():
        raise RuntimeError("Invalid video stream")

    result = subprocess.check_output([
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(path)
    ])

    seconds = float(result.decode().strip())

    if not 4.5 <= seconds <= 5.5:
        raise RuntimeError(
            f"Unexpected video duration: {seconds}"
        )

    return seconds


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
                "Previous episode task exists"
            )

        if path.exists():

            validate_video(path)

            print("REUSING SCENE:", index)

            return path

        task_id = saved.get("task_id")

        if not task_id:
            raise RuntimeError(
                "Previous payment status uncertain. "
                "Check WaveSpeed history."
            )

    else:

        if path.exists():
            raise RuntimeError(
                "Untracked video file exists"
            )

        payload = {
            "prompt": build_prompt(scene),
            "negative_prompt": NEGATIVE_PROMPT,
            "size": SIZE,
            "duration": DURATION,
            "seed": -1
        }

        save_json(task_file, {
            "episode_id": episode_id,
            "scene": index,
            "task_id": None,
            "status": "submitting",
            "estimated_cost_usd": str(SCENE_COST)
        })

        print(
            f"GENERATING SCENE {index}/9",
            flush=True
        )

        print(
            f"ESTIMATED COST: ${SCENE_COST}",
            flush=True
        )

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

        save_json(task_file, {
            "episode_id": episode_id,
            "scene": index,
            "task_id": task_id,
            "status": "submitted",
            "estimated_cost_usd": str(SCENE_COST)
        })

    print("TASK ID:", task_id, flush=True)

    deadline = time.monotonic() + 900

    while time.monotonic() < deadline:

        time.sleep(5)

        try:

            response = requests.get(
                f"{BASE}/predictions/{task_id}/result",
                headers=headers,
                timeout=30
            )

            if response.status_code in {
                429, 500, 502, 503, 504
            }:
                time.sleep(10)
                continue

            response.raise_for_status()

        except (
            requests.Timeout,
            requests.ConnectionError
        ):
            time.sleep(10)
            continue

        body = response.json()
        task = body.get("data", body)

        status = task.get("status")

        print(
            f"SCENE {index}: {status}",
            flush=True
        )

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

            seconds = validate_video(temporary)

            temporary.replace(path)

            save_json(task_file, {
                "episode_id": episode_id,
                "scene": index,
                "task_id": task_id,
                "status": "completed",
                "duration": seconds,
                "estimated_cost_usd": str(SCENE_COST)
            })

            print("SCENE READY:", path, flush=True)

            return path

        if status in {
            "failed",
            "cancelled",
            "canceled",
            "timeout",
            "deleted"
        }:

            save_json(task_file, {
                "episode_id": episode_id,
                "scene": index,
                "task_id": task_id,
                "status": status,
                "estimated_cost_usd": str(SCENE_COST)
            })

            raise RuntimeError(
                f"Scene {index} ended: {status}"
            )

    raise RuntimeError(
        "Generation timeout. "
        "Check existing task before retrying."
    )


def main():

    if not API_KEY:
        raise RuntimeError(
            "Missing WAVESPEED_API_KEY"
        )

    if os.getenv("ALLOW_PAID_GENERATION") != "true":
        raise RuntimeError(
            "Paid generation disabled"
        )

    if os.getenv("APPROVE_FULL_VIDEO") != "true":
        raise RuntimeError(
            "Full video approval required"
        )

    if config.get("video_model") != MODEL:
        raise RuntimeError(
            "Unexpected video model"
        )

    if config.get("scenes_per_short") != MAX_SCENES:
        raise RuntimeError(
            "Unexpected scene count"
        )

    if config.get("scene_duration_seconds") != DURATION:
        raise RuntimeError(
            "Unexpected scene duration"
        )

    if config.get("generation_size") != SIZE:
        raise RuntimeError(
            "Unexpected generation size"
        )

    if Decimal(str(config["scene_cost_usd"])) != SCENE_COST:
        raise RuntimeError(
            "Unexpected configured price"
        )

    scenes = story.get("scenes", [])

    if len(scenes) != MAX_SCENES:
        raise RuntimeError(
            "Exactly 9 scenes required"
        )

    estimated_cost = len(scenes) * SCENE_COST

    if estimated_cost > MAX_VIDEO_COST:
        raise RuntimeError(
            "Estimated video budget exceeded"
        )

    for index, scene in enumerate(scenes, 1):

        if scene.get("scene") != index:
            raise RuntimeError(
                "Invalid scene order"
            )

        if scene.get("duration") != DURATION:
            raise RuntimeError(
                "Invalid scene duration"
            )

        for field in [
            "background",
            "visual",
            "action",
            "camera",
            "lighting"
        ]:
            if not scene.get(field):
                raise RuntimeError(
                    f"Missing {field} in scene {index}"
                )

        build_prompt(scene)

    print("=" * 50)
    print("TEENVERSE AI CINEMATIC PRODUCTION")
    print("SCENES:", MAX_SCENES)
    print("DURATION: 45 seconds")
    print("ESTIMATED COST: $", estimated_cost)
    print("=" * 50)

    completed = []

    for index, scene in enumerate(scenes, 1):

        path = generate_scene(scene, index)

        completed.append(str(path))

        print(
            f"PROGRESS: {index}/9",
            flush=True
        )

    save_json(output / "production.json", {
        "episode_id": story["episode_id"],
        "title": story["title"],
        "scenes": completed,
        "duration": 45,
        "estimated_cost_usd": str(estimated_cost),
        "status": "completed"
    })

    print("=" * 50)
    print("ALL 9 CINEMATIC SCENES READY")
    print("TEENVERSE AI PRODUCTION COMPLETE")
    print("=" * 50)


if __name__ == "__main__":
    main()
