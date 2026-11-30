import json
import math
import subprocess
from pathlib import Path
from PIL import ImageDraw
from cartoon import render_scene

FPS = 24
WIDTH = 1280
HEIGHT = 720

OUTPUT = Path("videos")
OUTPUT.mkdir(exist_ok=True)

TEMP = Path("temp")
TEMP.mkdir(exist_ok=True)

story = json.loads(
    Path("episodes/episode.json").read_text(
        encoding="utf-8"
    )
)

manifest = json.loads(
    Path("audio/manifest.json").read_text(
        encoding="utf-8"
    )
)


def run(command):
    subprocess.run(command, check=True)


def duration(path):
    result = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(path)
    ])
    return float(result.decode().strip())


def animate(scene, speaker, t):

    phase = t * 3

    image = render_scene(scene, phase)

    names = scene.get("characters", [])

    names = [
        n for n in names
        if n in ["Benny", "Teddy", "Luna"]
    ]

    if not names:
        names = ["Benny", "Teddy", "Luna"]

    names = list(dict.fromkeys(names))[:3]

    spacing = WIDTH // (len(names) + 1)

    draw = ImageDraw.Draw(image)

    for i, name in enumerate(names):

        x = spacing * (i + 1)

        y = 400 + int(
            math.sin(phase + i) * 8
        )

        if name == speaker:

            mouth = 4 + int(
                abs(math.sin(t * 15)) * 12
            )

            draw.ellipse(
                (
                    x - 19,
                    y + 7,
                    x + 19,
                    y + 7 + mouth
                ),
                fill="#59333D"
            )

            if mouth > 9:
                draw.ellipse(
                    (
                        x - 9,
                        y + mouth,
                        x + 9,
                        y + mouth + 4
                    ),
                    fill="#F58D9C"
                )

        if (t + i * 0.7) % 4 < 0.13:

            for dx in [-33, 33]:

                draw.ellipse(
                    (
                        x + dx - 17,
                        y - 55,
                        x + dx + 17,
                        y - 15
                    ),
                    fill={
                        "Benny": "#FFF8F0",
                        "Teddy": "#B98455",
                        "Luna": "#F4A340"
                    }[name]
                )

                draw.line(
                    (
                        x + dx - 13,
                        y - 35,
                        x + dx + 13,
                        y - 35
                    ),
                    fill="#60483E",
                    width=4
                )

    return image


def make_clip(scene, line, output):

    audio = Path(line["audio"])
    speaker = line.get("speaker", "Narrator")

    seconds = duration(audio)

    frames = max(
        1, math.ceil(seconds * FPS)
    )

    command = [
        "ffmpeg", "-y",
        "-loglevel", "error",
        "-f", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{WIDTH}x{HEIGHT}",
        "-r", str(FPS),
        "-i", "pipe:0",
        "-i", str(audio),
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "22",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-ar", "44100",
        "-ac", "2",
        "-b:a", "128k",
        "-shortest",
        str(output)
    ]

    process = subprocess.Popen(
        command,
        stdin=subprocess.PIPE
    )

    try:
        for frame in range(frames):

            image = animate(
                scene,
                speaker,
                frame / FPS
            )

            process.stdin.write(
                image.tobytes()
            )

    finally:
        process.stdin.close()
        result = process.wait()

    if result != 0:
        raise RuntimeError(
            "Animation encoding failed"
        )


def concatenate(files, output):

    listing = TEMP / "concat.txt"

    listing.write_text(
        "\n".join(
            f"file '{p.resolve()}'"
            for p in files
        ),
        encoding="utf-8"
    )

    run([
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(listing),
        "-c", "copy",
        str(output)
    ])


def create_episode():

    clips = []

    for index, line in enumerate(
        manifest, start=1
    ):

        scene_index = int(line["scene"]) - 1

        scene = story["scenes"][scene_index]

        clip = TEMP / f"clip_{index:03d}.mp4"

        make_clip(scene, line, clip)

        clips.append(clip)

        print(
            "ANIMATED CLIP READY:",
            index,
            flush=True
        )

    if not clips:
        raise RuntimeError("No clips created")

    episode = OUTPUT / "episode.mp4"

    concatenate(clips, episode)

    return episode


def create_short(episode, start, filename):

    total = duration(episode)

    start = min(
        max(0, start),
        max(0, total - 45)
    )

    run([
        "ffmpeg", "-y",
        "-ss", str(start),
        "-i", str(episode),
        "-t", "45",
        "-vf",
        (
            "scale=720:1280:"
            "force_original_aspect_ratio=decrease,"
            "pad=720:1280:"
            "(ow-iw)/2:(oh-ih)/2:"
            "color=0x9DE4FF,"
            "setsar=1"
        ),
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "22",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "128k",
        str(OUTPUT / filename)
    ])


def main():

    episode = create_episode()

    total = duration(episode)

    create_short(
        episode, 0, "short_1.mp4"
    )

    create_short(
        episode, total / 2, "short_2.mp4"
    )

    metadata = {
        "title": story["title"],
        "description": story["description"],
        "short_title": story.get(
            "short_title", story["title"]
        ),
        "made_for_kids": True,
        "language": "en"
    }

    (OUTPUT / "details.json").write_text(
        json.dumps(metadata, indent=2),
        encoding="utf-8"
    )

    print("ALL ANIMATED VIDEOS READY")


if __name__ == "__main__":
    main()
