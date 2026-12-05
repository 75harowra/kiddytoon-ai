
import os
import json
import requests
import subprocess
from pathlib import Path
from urllib.parse import urlparse

VERSION = "2.0 DVIDS API Test"

ROOT = Path("airport_output")
ROOT.mkdir(exist_ok=True)

KEY = os.environ["DVIDS_API_KEY"].strip()
API = "https://api.dvidshub.net/asset"

ASSET_ID = "video:608288"
MAX_BYTES = 250 * 1024 * 1024

print("AIRPORT CRIME FILES")
print("VERSION:", VERSION)

try:
    response = requests.get(
        API,
        params={
            "api_key": KEY,
            "id": ASSET_ID
        },
        timeout=45,
        allow_redirects=False
    )
except requests.RequestException:
    raise RuntimeError("API connection failed") from None

print("API STATUS:", response.status_code)

if response.status_code != 200:
    raise RuntimeError("Asset API request failed")

asset = response.json()["results"]

if asset.get("id") != ASSET_ID:
    raise RuntimeError("Unexpected asset ID")

print("TITLE:", asset.get("title"))

files = asset.get("files", [])

def trusted(url):
    p = urlparse(url)
    return (
        p.scheme == "https"
        and p.hostname == "d34w7g4gy10iej.cloudfront.net"
        and p.path.lower().endswith(".mp4")
        and not p.username
        and not p.password
    )

options = [
    item for item in files
    if trusted(item.get("src", ""))
    and item.get("type") == "video/mp4"
    and 0 < int(item.get("size") or 0) <= MAX_BYTES
]

if not options:
    raise RuntimeError("No suitable MP4 available")

best = max(
    options,
    key=lambda item: (
        int(item.get("height") or 0),
        int(item.get("bitrate") or 0)
    )
)

print("WIDTH:", best.get("width"))
print("HEIGHT:", best.get("height"))
print("SIZE:", best.get("size"))

target = ROOT / "test_footage.mp4"
temporary = ROOT / "test_footage.part"

try:
    with requests.get(
        best["src"],
        stream=True,
        timeout=(20, 120),
        allow_redirects=False
    ) as video:

        print("DOWNLOAD STATUS:", video.status_code)

        if video.status_code != 200:
            raise RuntimeError("Download rejected")

        total = 0

        with temporary.open("wb") as file:
            for chunk in video.iter_content(1048576):
                if not chunk:
                    continue

                total += len(chunk)

                if total > MAX_BYTES:
                    raise RuntimeError("Size limit exceeded")

                file.write(chunk)

    check = subprocess.run([
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=codec_name",
        "-of", "csv=p=0",
        str(temporary)
    ], capture_output=True, text=True)

    if check.returncode != 0 or not check.stdout.strip():
        raise RuntimeError("Invalid video")

    temporary.replace(target)

finally:
    temporary.unlink(missing_ok=True)

report = {
    "version": VERSION,
    "asset_id": ASSET_ID,
    "title": asset.get("title"),
    "source": asset.get("url"),
    "credit": asset.get("credit"),
    "width": best.get("width"),
    "height": best.get("height"),
    "download_verified": True,
    "illustrative_only": True,
    "approved_for_publish": False
}

(ROOT / "download_test.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("SUCCESS: VIDEO DOWNLOADED")
print("VIDEO VERIFIED")
print("MANUAL REVIEW REQUIRED")
print("AUTOMATIC PUBLISHING DISABLED")
