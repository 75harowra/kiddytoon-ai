
import json
import subprocess
from pathlib import Path

config = json.loads(
    Path("config.json").read_text(encoding="utf-8")
)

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

WIDTH = config["resolution"]["width"]
HEIGHT = config["resolution"]["height"]
FPS = config["fps"]

SCENE_DURATION = 5
EXPECTED_SCENES = 9

OUTPUT = Path("videos")
OUTPUT.mkdir(exist_ok=True)

TEMP = Path("temp")
TEMP.mkdir(exist_ok=True)

CINEMATIC = Path("cinematic")


def run(command):
    subprocess.run(command, check=True)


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


def timestamp(seconds):

    ms = round(seconds * 1000)

    hours, ms = divmod(ms, 3600000)
    minutes, ms = divmod(ms, 60000)
    secs, ms = divmod(ms, 1000)

    return (
        f"{hours:02d}:{minutes:02d}:"
        f"{secs:02d},{ms:03d}"
    )


def create_audio(index):

    lines = [
        line for line in manifest
        if int(line["scene"]) == index
    ]

    audio_path = TEMP / f"audio_{index:02d}.wav"

    if not lines:

        run([
            "ffmpeg", "-y",
            "-f", "lavfi",
            "-i", "anullsrc=r=44100:cl=stereo",
            "-t", str(SCENE_DURATION),
            str(audio_path)
        ])

        return audio_path, []

    files = []
    captions = []
    elapsed = 0

    for number, line in enumerate(lines, 1):

        source = Path(line["audio"])

        if not source.exists():
            raise RuntimeError(
                f"Missing audio: {source}"
            )

        normalized = TEMP / (
            f"voice_{index:02d}_{number:02d}.wav"
        )

        run([
            "ffmpeg", "-y",
            "-i", str(source),
            "-ar", "44100",
            "-ac", "2",
            "-c:a", "pcm_s16le",
            str(normalized)
        ])

        seconds = duration(normalized)

        captions.append({
            "start": elapsed,
            "end": elapsed + seconds,
            "text": line["text"]
        })

        elapsed += seconds
        files.append(normalized)

    listing = TEMP / f"audio_{index:02d}.txt"

    listing.write_text(
        "\n".join(
            f"file '{p.resolve()}'"
            for p in files
        ),
        encoding="utf-8"
    )

    merged = TEMP / f"merged_{index:02d}.wav"

    run([
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(listing),
        "-c:a", "pcm_s16le",
        str(merged)
    ])

    actual = duration(merged)

    speed = max(
        1.0,
        actual / (SCENE_DURATION - 0.1)
    )

    if speed > 1.5:
        raise RuntimeError(
            f"Scene {index}: dialogue too long"
        )

    run([
        "ffmpeg", "-y",
        "-i", str(merged),
        "-af", f"atempo={speed},apad",
        "-t", str(SCENE_DURATION),
        "-ar", "44100",
        "-ac", "2",
        str(audio_path)
    ])

    for caption in captions:

        caption["start"] /= speed
        caption["end"] /= speed

    return audio_path, captions


def create_clip(index):

    source = CINEMATIC / f"scene_{index:02d}.mp4"

    if not source.exists():
        raise RuntimeError(
            f"Missing cinematic scene: {index}"
        )

    audio, captions = create_audio(index)

    clip = TEMP / f"clip_{index:02d}.mp4"

    filters = (
        f"scale={WIDTH}:{HEIGHT}:"
        "force_original_aspect_ratio=increase,"
        f"crop={WIDTH}:{HEIGHT},"
        "setsar=1,"
        f"fps={FPS},"
        "tpad=stop_mode=clone:stop_duration=5"
    )

    run([
        "ffmpeg", "-y",
        "-i", str(source),
        "-i", str(audio),
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-vf", filters,
        "-t", str(SCENE_DURATION),
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "44100",
        "-ac", "2",
        str(clip)
    ])

    print("SCENE READY:", index)

    return clip, captions


def create_subtitles(captions):

    blocks = []

    for number, caption in enumerate(captions, 1):

        blocks.append(
            f"{number}\n"
            f"{timestamp(caption['start'])} --> "
            f"{timestamp(caption['end'])}\n"
            f"{caption['text']}\n"
        )

    path = TEMP / "subtitles.srt"

    path.write_text(
        "\n".join(blocks),
        encoding="utf-8"
    )

    return path


def main():

    available = [
        index
        for index in range(1, EXPECTED_SCENES + 1)
        if (
            CINEMATIC / f"scene_{index:02d}.mp4"
        ).exists()
    ]

    if not available:
        raise RuntimeError("No cinematic scenes found")

    test_mode = available == [1]

    if not test_mode:

        if available != list(
            range(1, EXPECTED_SCENES + 1)
        ):
            raise RuntimeError(
                "Incomplete cinematic scenes"
            )

    clips = []
    captions = []

    for index in available:

        clip, scene_captions = create_clip(index)

        clips.append(clip)

        offset = (index - 1) * SCENE_DURATION

        for caption in scene_captions:

            captions.append({
                "start": offset + caption["start"],
                "end": offset + caption["end"],
                "text": caption["text"]
            })

    listing = TEMP / "concat.txt"

    listing.write_text(
        "\n".join(
            f"file '{p.resolve()}'"
            for p in clips
        ),
        encoding="utf-8"
    )

    merged = TEMP / "merged.mp4"

    run([
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(listing),
        "-c", "copy",
        str(merged)
    ])

    filename = (
        "test_preview.mp4"
        if test_mode
        else "short_1.mp4"
    )

    final = OUTPUT / filename

    command = [
        "ffmpeg", "-y",
        "-i", str(merged)
    ]

    if captions:

        create_subtitles(captions)

        command += [
            "-vf",
            (
                "subtitles=temp/subtitles.srt:"
                "force_style='FontName=DejaVu Sans,"
                "FontSize=14,Bold=1,"
                "Outline=2,Alignment=2,"
                "MarginV=45'"
            )
        ]

    command += [
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        "-t", str(len(available) * SCENE_DURATION),
        str(final)
    ]

    run(command)

    metadata = {
        "title": story.get(
            "short_title", story["title"]
        ),
        "description": story["description"],
        "hashtags": story.get("hashtags", []),
        "made_for_kids": config["made_for_kids"],
        "language": "en",
        "duration": round(duration(final), 2),
        "test_mode": test_mode,
        "publish_allowed": (
            not test_mode
            and config.get("auto_publish", False)
        )
    }

    (OUTPUT / "details.json").write_text(
        json.dumps(
            metadata,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    print("VIDEO READY:", final)

    if test_mode:
        print("TEST ONLY - DO NOT PUBLISH")
    else:
        print("TEENVERSE SHORT READY")


if __name__ == "__main__":
    main()
