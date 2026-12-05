
import json
import subprocess
import requests
from pathlib import Path
from urllib.parse import urlparse

VERSION = "1.0 Verified Footage Downloader"

ROOT = Path("airport_output")
CLIPS = ROOT / "approved_clips"
CLIPS.mkdir(parents=True, exist_ok=True)

SOURCE = ROOT / "airport_footage.json"
REVIEW = Path("airport_approved.json")

MAX_BYTES = 250 * 1024 * 1024

def load(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )

def save(path, data):
    path.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

def verify_video(path):
    result = subprocess.run([
        "ffprobe",
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=codec_name",
        "-of", "csv=p=0",
        str(path)
    ], capture_output=True, text=True)

    return (
        result.returncode == 0
        and bool(result.stdout.strip())
    )

def trusted_url(url):
    parsed = urlparse(url)
    host = parsed.hostname or ""

    return (
        parsed.scheme == "https"
        and (
            host == "dvidshub.net"
            or host.endswith(".dvidshub.net")
        )
    )

def download(url, target):

    if not trusted_url(url):
        raise RuntimeError("Unapproved download host")

    temporary = target.with_suffix(".part")

    try:
        with requests.get(
            url,
            stream=True,
            timeout=(20, 120),
            allow_redirects=False
        ) as response:

            if response.status_code != 200:
                raise RuntimeError(
                    f"Download HTTP {response.status_code}"
                )

            size = 0

            with temporary.open("wb") as file:
                for chunk in response.iter_content(
                    chunk_size=1024 * 1024
                ):
                    if not chunk:
                        continue

                    size += len(chunk)

                    if size > MAX_BYTES:
                        raise RuntimeError(
                            "Video exceeds size limit"
                        )

                    file.write(chunk)

        if not verify_video(temporary):
            raise RuntimeError("Invalid video file")

        temporary.replace(target)

    finally:
        temporary.unlink(missing_ok=True)

print("AIRPORT CRIME FILES")
print("DOWNLOADER:", VERSION)

if not SOURCE.exists():
    raise RuntimeError("Footage report missing")

footage = load(SOURCE)

videos = {
    str(item["id"]): item
    for item in footage["videos"]
}

print("AVAILABLE VIDEOS:", len(videos))

if not REVIEW.exists():

    save(
        ROOT / "footage_review_required.json",
        {
            "status": "manual_review_required",
            "total_candidates": len(videos),
            "approved_for_publish": False,
            "videos": list(videos.values())
        }
    )

    raise RuntimeError(
        "Manual footage approval required"
    )

review = load(REVIEW)

approved = []
seen = set()

for item in review["clips"]:

    scene = int(item["scene"])
    asset_id = str(item["id"])

    if scene not in range(1, 11):
        raise RuntimeError("Invalid scene number")

    if scene in seen:
        raise RuntimeError("Duplicate scene")

    if asset_id not in videos:
        raise RuntimeError("Unknown footage ID")

    if item.get("license_verified") is not True:
        raise RuntimeError("License not verified")

    if item.get("approved_for_publish") is not True:
        raise RuntimeError("Footage not approved")

    if not item.get("license"):
        raise RuntimeError("License details missing")

    if not item.get("download_url"):
        raise RuntimeError("Download URL missing")

    source = videos[asset_id]

    target = CLIPS / f"scene_{scene:02d}.mp4"

    print("DOWNLOADING SCENE:", scene)

    download(item["download_url"], target)

    approved.append({
        "scene": scene,
        "id": asset_id,
        "file": target.name,
        "url": source.get("url"),
        "credit": item.get("credit") or source.get("credit"),
        "license": item["license"],
        "license_verified": True,
        "approved_for_publish": True
    })

    seen.add(scene)

    print("VERIFIED SCENE:", scene)

if seen != set(range(1, 11)):
    raise RuntimeError("Ten approved scenes required")

approved.sort(key=lambda item: item["scene"])

save(
    CLIPS / "approved.json",
    {
        "version": VERSION,
        "clips": approved,
        "episode_approved_for_publish": False
    }
)

print("SUCCESS: ALL 10 CLIPS READY")
print("EDITOR INPUT PREPARED")
print("AUTOMATIC PUBLISHING DISABLED")
