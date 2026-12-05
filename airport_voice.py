
import asyncio
import json
from pathlib import Path
import edge_tts

VERSION = "1.0 Documentary Voice"

OUT = Path("airport_output")
SOURCE = OUT / "airport_scripts.json"
VOICE_DIR = OUT / "audio"

VOICE_DIR.mkdir(parents=True, exist_ok=True)

VOICE = "en-US-GuyNeural"
RATE = "-8%"
PITCH = "-8Hz"

async def generate_voice(text, destination):
    for attempt in range(3):
        try:
            communicate = edge_tts.Communicate(
                text=text,
                voice=VOICE,
                rate=RATE,
                pitch=PITCH
            )

            await communicate.save(str(destination))

            if destination.stat().st_size == 0:
                raise RuntimeError("Empty audio file")

            print(f"SUCCESS: {destination}")
            return

        except Exception:
            if attempt == 2:
                raise

            await asyncio.sleep(5)

async def main():

    if not SOURCE.exists():
        raise RuntimeError("Scripts file not found")

    data = json.loads(
        SOURCE.read_text(encoding="utf-8")
    )

    scripts = data.get("scripts", [])

    if not scripts:
        raise RuntimeError("No scripts found")

    for index, script in enumerate(scripts, 1):

        scenes = script.get("scenes") or script.get("narration")

        if not isinstance(scenes, list) or not scenes:
            raise RuntimeError(
                f"Missing scenes in script {index}"
            )

        folder = VOICE_DIR / f"episode_{index:02d}"
        folder.mkdir(exist_ok=True)

        for number, scene in enumerate(scenes, 1):

            text = (
                scene.get("narration")
                or scene.get("text")
                or scene.get("voiceover")
                or ""
            )

            if not isinstance(text, str) or not text.strip():
                raise RuntimeError(
                    f"Missing narration in scene {number}"
                )

            destination = folder / f"scene_{number:02d}.mp3"

            await generate_voice(
                text.strip(),
                destination
            )

            await asyncio.sleep(1)

    print("ALL DOCUMENTARY AUDIO COMPLETED")

if __name__ == "__main__":
    asyncio.run(main())
