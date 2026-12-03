
import asyncio
import json
import subprocess
import edge_tts
from pathlib import Path

story_path = Path("episodes/episode.json")

story = json.loads(
    story_path.read_text(encoding="utf-8")
)

characters = json.loads(
    Path("characters.json").read_text(
        encoding="utf-8"
    )
)

output = Path("audio")
output.mkdir(exist_ok=True)

MAX_DIALOGUE_DURATION = 4.8

VOICES = {
    "Narrator": {
        "voice": "en-US-AriaNeural",
        "pitch": "-5Hz"
    }
}

for character in characters["characters"]:
    VOICES[character["name"]] = {
        "voice": character["voice"],
        "pitch": "+0Hz"
    }


def duration(path):

    result = subprocess.check_output([
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(path)
    ])

    return float(result.decode().strip())


async def generate_voice(
    text, speaker, path, rate=5
):

    settings = VOICES.get(
        speaker,
        VOICES["Narrator"]
    )

    for attempt in range(3):

        try:

            path.unlink(missing_ok=True)

            communicate = edge_tts.Communicate(
                text=text,
                voice=settings["voice"],
                rate=f"+{rate}%",
                pitch=settings["pitch"]
            )

            await communicate.save(str(path))

            if not path.exists():
                raise RuntimeError("Audio missing")

            if path.stat().st_size == 0:
                raise RuntimeError("Empty audio")

            seconds = duration(path)

            if seconds <= 0:
                raise RuntimeError(
                    "Invalid audio duration"
                )

            return seconds

        except Exception as error:

            print("VOICE ERROR:", str(error))

            if attempt == 2:
                raise

            await asyncio.sleep(5)


def shorten_text(text, limit):

    words = text.split()

    if len(words) <= limit:
        return text

    return (
        " ".join(words[:limit])
        .rstrip(",;:!?-")
        + "..."
    )


async def render_scene(
    scene_index, dialogue, rate
):

    manifest = []
    total = 0

    for line_index, line in enumerate(
        dialogue, start=1
    ):

        speaker = line.get(
            "speaker", "Narrator"
        )

        text = str(
            line.get("text", "")
        ).strip()

        if not text:
            continue

        filename = (
            f"scene_{scene_index:02d}"
            f"_line_{line_index:02d}.mp3"
        )

        path = output / filename

        seconds = await generate_voice(
            text,
            speaker,
            path,
            rate
        )

        total += seconds

        manifest.append({
            "scene": scene_index,
            "speaker": speaker,
            "text": text,
            "audio": str(path),
            "duration": round(seconds, 3)
        })

    return manifest, total


async def process_scene(index, scene):

    dialogue = [
        {
            "speaker": line.get(
                "speaker", "Narrator"
            ),
            "text": str(
                line.get("text", "")
            ).strip()
        }
        for line in scene.get("dialogue", [])
        if str(line.get("text", "")).strip()
    ]

    if not dialogue:
        return [], 0

    for rate in [5, 15, 25, 35]:

        manifest, total = await render_scene(
            index,
            dialogue,
            rate
        )

        print(
            f"SCENE {index}: "
            f"{total:.2f}s at +{rate}%"
        )

        if total <= MAX_DIALOGUE_DURATION:

            scene["dialogue"] = dialogue

            return manifest, total

    print(
        f"SHORTENING SCENE {index}"
    )

    for word_budget in [10, 8, 6, 4]:

        selected = dialogue[:2]

        limit = max(
            1,
            word_budget // len(selected)
        )

        shortened = [
            {
                "speaker": line["speaker"],
                "text": shorten_text(
                    line["text"],
                    limit
                )
            }
            for line in selected
        ]

        manifest, total = await render_scene(
            index,
            shortened,
            20
        )

        if total <= MAX_DIALOGUE_DURATION:

            scene["dialogue"] = shortened

            return manifest, total

    print(
        f"USING SHORT FALLBACK FOR SCENE {index}"
    )

    fallback = [{
        "speaker": dialogue[0]["speaker"],
        "text": "..."
    }]

    # Keep the scene silent rather than
    # invent unrelated spoken dialogue.

    scene["dialogue"] = []

    return [], 0


async def main():

    scenes = story.get("scenes", [])

    if len(scenes) != 9:
        raise RuntimeError(
            "Exactly 9 scenes required"
        )

    for old_audio in output.glob(
        "scene_*_line_*.mp3"
    ):
        old_audio.unlink()

    manifest_path = output / "manifest.json"
    manifest_path.unlink(missing_ok=True)

    manifest = []
    total_duration = 0

    for index, scene in enumerate(
        scenes, start=1
    ):

        entries, seconds = await process_scene(
            index,
            scene
        )

        if seconds > MAX_DIALOGUE_DURATION:
            raise RuntimeError(
                f"Scene {index}: dialogue too long"
            )

        manifest.extend(entries)
        total_duration += seconds

        print(
            f"SCENE {index}/9 READY: "
            f"{seconds:.2f} seconds"
        )

    if not manifest:
        raise RuntimeError(
            "No dialogue generated"
        )

    story["short_script"] = " ".join(
        line["text"]
        for scene in scenes
        for line in scene.get("dialogue", [])
    )

    story_path.write_text(
        json.dumps(
            story,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    manifest_path.write_text(
        json.dumps(
            manifest,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    print("=" * 50)
    print("ALL TEENVERSE VOICES READY")
    print("ALL SCENES VALIDATED")
    print(
        "TOTAL DIALOGUE:",
        round(total_duration, 2),
        "seconds"
    )
    print("=" * 50)


if __name__ == "__main__":
    asyncio.run(main())
