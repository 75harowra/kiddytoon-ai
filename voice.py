
import asyncio
import json
import edge_tts
from pathlib import Path

story = json.loads(
    Path("episodes/episode.json").read_text(
        encoding="utf-8"
    )
)

output = Path("audio")
output.mkdir(exist_ok=True)

VOICES = {
    "Benny": {
        "voice": "en-US-GuyNeural",
        "pitch": "+25Hz",
        "rate": "+5%"
    },
    "Teddy": {
        "voice": "en-US-ChristopherNeural",
        "pitch": "-5Hz",
        "rate": "-10%"
    },
    "Luna": {
        "voice": "en-US-JennyNeural",
        "pitch": "+20Hz",
        "rate": "+5%"
    },
    "Narrator": {
        "voice": "en-US-AriaNeural",
        "pitch": "+0Hz",
        "rate": "-10%"
    }
}


async def generate_voice(text, speaker, path):

    settings = VOICES.get(
        speaker,
        VOICES["Narrator"]
    )

    for attempt in range(3):
        try:
            communicate = edge_tts.Communicate(
                text=text,
                voice=settings["voice"],
                rate=settings["rate"],
                pitch=settings["pitch"]
            )

            await communicate.save(str(path))

            if path.exists() and path.stat().st_size > 0:
                print("SUCCESS:", path.name)
                return

            raise RuntimeError("Empty audio file")

        except Exception:
            if attempt == 2:
                raise

            await asyncio.sleep(5)


async def main():

    manifest = []

    for scene_index, scene in enumerate(
        story["scenes"], start=1
    ):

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

            await generate_voice(
                text, speaker, path
            )

            manifest.append({
                "scene": scene_index,
                "speaker": speaker,
                "text": text,
                "audio": str(path)
            })

    short_script = story.get(
        "short_script", ""
    ).strip()

    if short_script:
        await generate_voice(
            short_script,
            "Narrator",
            output / "short.mp3"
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

    print("ALL VOICES GENERATED")


if __name__ == "__main__":
    asyncio.run(main())
