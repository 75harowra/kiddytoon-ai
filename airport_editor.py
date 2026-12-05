
import json
import subprocess
from pathlib import Path

VERSION = "1.0 Documentary Editor"

ROOT = Path("airport_output")
AUDIO = ROOT / "audio" / "episode_01"
CLIPS = ROOT / "approved_clips"
WORK = ROOT / "editor_work"
FINAL = ROOT / "final"

WORK.mkdir(parents=True, exist_ok=True)
FINAL.mkdir(parents=True, exist_ok=True)

WIDTH = 1920
HEIGHT = 1080
FPS = 30

def run(args):
    subprocess.run(args, check=True)

def duration(path):
    result = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path)
    ])
    return float(result.strip())

script = json.loads(
    (ROOT / "script_1.json").read_text(
        encoding="utf-8"
    )
)

scenes = script["scenes"]

if len(scenes) != 10:
    raise RuntimeError("Expected 10 scenes")

manifest_path = CLIPS / "approved.json"

if not manifest_path.exists():
    raise RuntimeError(
        "Approved footage manifest required"
    )

manifest = json.loads(
    manifest_path.read_text(encoding="utf-8")
)

approved = {
    int(item["scene"]): item
    for item in manifest["clips"]
    if item.get("license_verified") is True
    and item.get("approved_for_publish") is True
}

segments = []
credits = []

print("AIRPORT CRIME FILES")
print("EDITOR VERSION:", VERSION)

for scene in scenes:

    number = int(scene["scene"])

    audio = AUDIO / f"scene_{number:02d}.mp3"

    if not audio.exists():
        raise RuntimeError(f"Missing audio: {audio}")

    if number not in approved:
        raise RuntimeError(
            f"No approved footage for scene {number}"
        )

    item = approved[number]

    clip = CLIPS / Path(item["file"]).name

    if not clip.exists():
        raise RuntimeError(f"Missing clip: {clip}")

    seconds = duration(audio)

    output = WORK / f"scene_{number:02d}.mp4"

    fade_out = max(0, seconds - 0.35)

    filters = (
        f"scale={WIDTH}:{HEIGHT}:"
        "force_original_aspect_ratio=increase,"
        f"crop={WIDTH}:{HEIGHT},"
        f"fps={FPS},setsar=1,"
        "eq=contrast=1.04:saturation=0.90,"
        "fade=t=in:st=0:d=0.25,"
        f"fade=t=out:st={fade_out}:d=0.35,"
        "drawtext=text='ILLUSTRATIVE FOOTAGE':"
        "fontsize=26:fontcolor=white:"
        "box=1:boxcolor=black@0.65:"
        "boxborderw=10:x=40:y=40"
    )

    run([
        "ffmpeg", "-y",
        "-stream_loop", "-1",
        "-i", str(clip),
        "-i", str(audio),
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-vf", filters,
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-t", str(seconds),
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "19",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "48000",
        "-ac", "2",
        str(output)
    ])

    segments.append(output)

    credits.append({
        "scene": number,
        "source": item.get("url"),
        "credit": item.get("credit"),
        "license": item.get("license")
    })

    print("SCENE COMPLETED:", number)

concat = WORK / "concat.txt"

concat.write_text(
    "\n".join(
        f"file '{p.name}'"
        for p in segments
    ),
    encoding="utf-8"
)

movie = FINAL / "airport_episode_01.mp4"

run([
    "ffmpeg", "-y",
    "-f", "concat",
    "-safe", "0",
    "-i", str(concat),
    "-c", "copy",
    "-movflags", "+faststart",
    str(movie)
])

report = {
    "version": VERSION,
    "title": script.get("title"),
    "source": script.get("source"),
    "resolution": "1920x1080",
    "duration": duration(movie),
    "scenes": len(segments),
    "credits": credits,
    "approved_for_publish": False
}

(FINAL / "production_report.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("SUCCESS: Documentary rendered")
print("VIDEO:", movie)
print("MANUAL REVIEW REQUIRED")
print("AUTOMATIC PUBLISHING DISABLED")
