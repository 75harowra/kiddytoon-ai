
import json
import subprocess
from pathlib import Path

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
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path)
    ])

    return float(result.decode().strip())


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


def make_clip(image, audio, output):

    seconds = duration(audio)

    frames = max(
        1, int(seconds * 24) + 1
    )

    animation = (
        "scale=2560:1440,"
        "zoompan="
        "z='min(zoom+0.0004,1.08)':"
        "x='iw/2-iw/zoom/2':"
        "y='ih/2-ih/zoom/2':"
        f"d={frames}:"
        "s=1280x720:fps=24"
    )

    run([
        "ffmpeg", "-y",
        "-i", str(image),
        "-i", str(audio),
        "-vf", animation,
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-ar", "44100",
        "-ac", "2",
        "-b:a", "128k",
        "-shortest",
        str(output)
    ])


def create_episode():

    clips = []

    for index, line in enumerate(
        manifest, start=1
    ):

        scene = int(line["scene"])

        image = Path(
            f"images/scene_{scene:02d}.png"
        )

        audio = Path(line["audio"])

        if not image.exists():
            raise RuntimeError(
                f"Missing image: {image}"
            )

        if not audio.exists():
            raise RuntimeError(
                f"Missing audio: {audio}"
            )

        clip = TEMP / f"clip_{index:03d}.mp4"

        make_clip(image, audio, clip)

        clips.append(clip)

        print("SCENE CLIP READY:", index)

    if not clips:
        raise RuntimeError("No clips created")

    episode = OUTPUT / "episode.mp4"

    concatenate(clips, episode)

    print("EPISODE READY:", episode)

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
        "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "128k",
        str(OUTPUT / filename)
    ])

    print("SHORT READY:", filename)


def main():

    episode = create_episode()

    total = duration(episode)

    create_short(
        episode,
        0,
        "short_1.mp4"
    )

    create_short(
        episode,
        total / 2,
        "short_2.mp4"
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

    print("ALL CARTOON VIDEOS READY")


if __name__ == "__main__":
    main()
