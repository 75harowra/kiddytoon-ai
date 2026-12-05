
import os
import json
import math
import hashlib
import subprocess
from pathlib import Path
from datetime import datetime, timezone

VERSION = "2.0 Cinematic Documentary"

ROOT = Path("airport_output")
AUDIO = ROOT / "audio" / "episode_01"
CLIPS = ROOT / "downloaded_clips"
WORK = ROOT / "editor_work"
FINAL = ROOT / "final"

SCRIPT = ROOT / "script_1.json"
DOWNLOADS = ROOT / "airport_downloads.json"
APPROVAL = Path("airport_approved.json")

WORK.mkdir(parents=True, exist_ok=True)
FINAL.mkdir(parents=True, exist_ok=True)

WIDTH = 1920
HEIGHT = 1080
FPS = 30

FONT = (
    "/usr/share/fonts/truetype/"
    "dejavu/DejaVuSans-Bold.ttf"
)

PREVIEW = (
    os.getenv("AIRPORT_PREVIEW", "true")
    .lower() == "true"
)


def run(args):

    subprocess.run(
        args,
        check=True
    )


def read_json(path):

    if not path.exists():

        raise RuntimeError(
            f"Missing required file: {path}"
        )

    return json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )


def duration(path):

    result = subprocess.check_output([
        "ffprobe",
        "-v", "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(path)
    ])

    seconds = float(result.strip())

    if not math.isfinite(seconds) or seconds <= 0:

        raise RuntimeError(
            f"Invalid duration: {path}"
        )

    return seconds


def checksum(path):

    digest = hashlib.sha256()

    with path.open("rb") as file:

        for chunk in iter(
            lambda: file.read(1048576),
            b""
        ):

            digest.update(chunk)

    return digest.hexdigest()


def encode_options():

    return [
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "19",
        "-pix_fmt", "yuv420p",
        "-r", str(FPS),
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "48000",
        "-ac", "2"
    ]


def create_title(output, closing=False):

    title = (
        "END OF EPISODE"
        if closing
        else "AIRPORT CRIME FILES"
    )

    subtitle = (
        "Sources and footage credits in report"
        if closing
        else "GLOBAL INVESTIGATIVE DOCUMENTARY"
    )

    seconds = 3 if closing else 4

    filters = (
        f"drawtext=fontfile={FONT}:"
        f"text='{title}':"
        "fontsize=82:"
        "fontcolor=white:"
        "x=(w-tw)/2:y=h/2-100,"
        f"drawtext=fontfile={FONT}:"
        f"text='{subtitle}':"
        "fontsize=30:"
        "fontcolor=0xD4B477:"
        "x=(w-tw)/2:y=h/2+20,"
        "drawbox=x=760:y=610:"
        "w=400:h=4:color=0xD4B477:t=fill,"
        "fade=t=in:st=0:d=0.6,"
        f"fade=t=out:st={seconds-0.6}:d=0.6"
    )

    if PREVIEW:

        filters += (
            f",drawtext=fontfile={FONT}:"
            "text='PRIVATE REVIEW ONLY':"
            "fontsize=24:"
            "fontcolor=white:"
            "x=(w-tw)/2:y=h-80"
        )

    run([
        "ffmpeg", "-y",
        "-hide_banner",
        "-loglevel", "error",
        "-f", "lavfi",
        "-i",
        f"color=c=0x08111D:s={WIDTH}x{HEIGHT}:r={FPS}",
        "-f", "lavfi",
        "-i",
        "anullsrc=r=48000:cl=stereo",
        "-vf", filters,
        "-t", str(seconds),
        *encode_options(),
        str(output)
    ])


def render_scene(number, audio, clip, output):

    seconds = duration(audio)
    clip_seconds = duration(clip)

    fade_in = min(0.35, seconds / 4)
    fade_out = min(0.45, seconds / 4)

    fade_start = seconds - fade_out

    start = max(
        0,
        (clip_seconds - seconds) / 3
    )

    filters = (
        f"scale={WIDTH}:{HEIGHT}:"
        "force_original_aspect_ratio=decrease,"
        f"pad={WIDTH}:{HEIGHT}:"
        "(ow-iw)/2:(oh-ih)/2:black,"
        f"fps={FPS},setsar=1,"
        "eq=contrast=1.05:"
        "brightness=-0.015:"
        "saturation=0.88,"
        f"fade=t=in:st=0:d={fade_in},"
        f"fade=t=out:st={fade_start}:"
        f"d={fade_out},"
        "drawbox=x=0:y=0:"
        "w=iw:h=60:"
        "color=black@0.60:t=fill,"
        f"drawtext=fontfile={FONT}:"
        "text='ILLUSTRATIVE FOOTAGE':"
        "fontsize=24:"
        "fontcolor=white:"
        "x=40:y=18,"
        f"drawtext=fontfile={FONT}:"
        "text='AIRPORT CRIME FILES':"
        "fontsize=24:"
        "fontcolor=0xD4B477:"
        "x=w-tw-40:y=18,"
        f"drawtext=fontfile={FONT}:"
        f"text='CHAPTER {number:02d} / 10':"
        "fontsize=25:"
        "fontcolor=white:"
        "box=1:"
        "boxcolor=black@0.65:"
        "boxborderw=12:"
        "x=40:y=h-90"
    )

    if PREVIEW:

        filters += (
            f",drawtext=fontfile={FONT}:"
            "text='PRIVATE REVIEW ONLY':"
            "fontsize=26:"
            "fontcolor=white:"
            "box=1:"
            "boxcolor=black@0.70:"
            "boxborderw=12:"
            "x=w-tw-40:y=h-90"
        )

    run([
        "ffmpeg", "-y",
        "-hide_banner",
        "-loglevel", "error",
        "-stream_loop", "-1",
        "-ss", str(start),
        "-i", str(clip),
        "-i", str(audio),
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-vf", filters,
        "-af",
        "highpass=f=70,"
        "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-t", str(seconds),
        *encode_options(),
        str(output)
    ])

    return {
        "scene": number,
        "narration_duration": seconds,
        "footage_duration": clip_seconds,
        "footage_loop_required":
            clip_seconds < seconds
    }


def main():

    print("AIRPORT CRIME FILES GLOBAL")
    print("EDITOR VERSION:", VERSION)
    print("PREVIEW MODE:", PREVIEW)

    if not Path(FONT).exists():

        raise RuntimeError(
            "Required font not installed"
        )

    script = read_json(SCRIPT)
    downloads = read_json(DOWNLOADS)

    scenes = script.get("scenes", [])

    if sorted(
        int(s["scene"]) for s in scenes
    ) != list(range(1, 11)):

        raise RuntimeError(
            "Expected scenes 1 to 10"
        )

    clips = {}

    for item in downloads.get("clips", []):

        if item.get("download_verified") is not True:
            continue

        number = int(item["scene"])

        if number in clips:

            raise RuntimeError(
                "Duplicate scene in downloads"
            )

        clips[number] = item

    if set(clips) != set(range(1, 11)):

        raise RuntimeError(
            "Ten verified downloads required"
        )

    approved = {}

    if not PREVIEW:

        approval = read_json(APPROVAL)

        for item in approval.get("clips", []):

            if (
                item.get("license_verified") is True
                and item.get("footage_verified") is True
                and item.get("approved_for_publish") is True
                and item.get("illustrative_only") is True
                and item.get("license")
            ):

                approved[int(item["scene"])] = item

    validated = []
    hashes = set()

    for number in range(1, 11):

        item = clips[number]

        audio = AUDIO / (
            f"scene_{number:02d}.mp3"
        )

        clip = CLIPS / Path(
            item["file"]
        ).name

        if not audio.exists():

            raise RuntimeError(
                f"Missing audio: {audio}"
            )

        if not clip.exists():

            raise RuntimeError(
                f"Missing footage: {clip}"
            )

        actual_hash = checksum(clip)

        if actual_hash != item.get("sha256"):

            raise RuntimeError(
                f"Checksum mismatch: {clip}"
            )

        if actual_hash in hashes:

            raise RuntimeError(
                "Duplicate footage detected"
            )

        hashes.add(actual_hash)

        if not PREVIEW:

            review = approved.get(number, {})

            if (
                review.get("sha256") != actual_hash
                or review.get("asset_id")
                != item.get("asset_id")
            ):

                raise RuntimeError(
                    f"Scene {number} requires approval"
                )

        validated.append(
            (number, audio, clip, item)
        )

    segments = []
    credits = []
    timeline = []

    intro = WORK / "intro.mp4"

    create_title(intro)

    segments.append(intro)

    for number, audio, clip, item in validated:

        output = WORK / (
            f"scene_{number:02d}.mp4"
        )

        details = render_scene(
            number,
            audio,
            clip,
            output
        )

        timeline.append(details)

        segments.append(output)

        credits.append({
            "scene": number,
            "asset_id": item.get("asset_id"),
            "title": item.get("title"),
            "source": item.get("url"),
            "credit": item.get("credit"),
            "sha256": item.get("sha256"),
            "license": approved.get(
                number, {}
            ).get("license"),
            "license_verified":
                number in approved,
            "illustrative_only": True
        })

        print(
            "SCENE COMPLETED:",
            number,
            "/ 10",
            flush=True
        )

    outro = WORK / "outro.mp4"

    create_title(
        outro,
        closing=True
    )

    segments.append(outro)

    concat = WORK / "concat.txt"

    concat.write_text(
        "\n".join(
            f"file '{p.name}'"
            for p in segments
        ),
        encoding="utf-8"
    )

    movie = FINAL / (
        "airport_episode_01_preview.mp4"
        if PREVIEW
        else "airport_episode_01.mp4"
    )

    run([
        "ffmpeg", "-y",
        "-hide_banner",
        "-loglevel", "error",
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat),
        "-c", "copy",
        "-movflags", "+faststart",
        str(movie)
    ])

    report = {
        "version": VERSION,
        "channel": "Airport Crime Files Global",
        "episode": 1,
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "title": script.get("title"),
        "source": script.get("source"),
        "video": movie.name,
        "resolution": "1920x1080",
        "fps": FPS,
        "duration": duration(movie),
        "scenes": 10,
        "preview": PREVIEW,
        "timeline": timeline,
        "credits": credits,
        "manual_review_required": True,
        "approved_for_publish": False,
        "automatic_publishing": False
    }

    (FINAL / "production_report.json").write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("================================")
    print("SUCCESS: DOCUMENTARY RENDERED")
    print("VIDEO:", movie)
    print("DURATION:", report["duration"])
    print("MANUAL REVIEW REQUIRED")
    print("AUTOMATIC PUBLISHING DISABLED")
    print("================================")


if __name__ == "__main__":
    main()
