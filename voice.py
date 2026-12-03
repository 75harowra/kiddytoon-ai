
import asyncio
import json
import subprocess
import edge_tts
from pathlib import Path

story = json.loads(
    Path("episodes/episode.json").read_text(
        encoding="utf-8"
    )
)

characters = json.loads(
    Path("characters.json").read_text(
        encoding="utf-8"
    )
)

output = Path("audio")
output.mkdir(exist_ok=True)

VOICES = {
    "Narrator": {
        "voice": "en-US-AriaNeural",
        "pitch": "-5Hz",
        "rate": "+0%"
    }
}

for character in characters["characters"]:
    VOICES[character["name"]] = {
        "voice": character["voice"],
        "pitch": "+0Hz",
        "rate": "+5%"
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


async def generate_voice(text, speaker, path):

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
                rate=settings["rate"],
                pitch=settings["pitch"]
            )

            await communicate.save(str(path))

            if not path.exists():
                raise RuntimeError("Audio missing")

            if path.stat().st_size == 0:
                raise RuntimeError("Empty audio")

            seconds = duration(path)

            print(
                "VOICE READY:",
                speaker,
                path.name,
                round(seconds, 2)
            )

            return seconds

        except Exception as error:

            print("VOICE ERROR:", str(error))

            if attempt == 2:
                raise

            await asyncio.sleep(5)


async def main():

    manifest = []
    total_duration = 0

    for scene_index, scene in enumerate(
        story["scenes"], start=1
    ):

        scene_duration = 0

        for line_index, line in enumerate(
            scene.get("dialogue", []), start=1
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
                path
            )

            scene_duration += seconds
            total_duration += seconds

            manifest.append({
                "scene": scene_index,
                "speaker": speaker,
                "text": text,
                "audio": str(path),
                "duration": round(seconds, 3)
            })

        print(
            "SCENE:",
            scene_index,
            "DIALOGUE DURATION:",
            round(scene_duration, 2)
        )

        if scene_duration > 5:
            print(
                "WARNING: Dialogue exceeds "
                "scene duration"
            )

    if not manifest:
        raise RuntimeError("No dialogue generated")

    Path("audio/manifest.json").write_text(
        json.dumps(
            manifest,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    print("ALL TEENVERSE VOICES READY")
    print(
        "TOTAL DIALOGUE:",
        round(total_duration, 2),
        "seconds"
    )


if __name__ == "__main__":
    asyncio.run(main())
