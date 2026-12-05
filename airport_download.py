
import os
import json
import time
import hashlib
import requests
import subprocess
from pathlib import Path
from urllib.parse import urlparse
from datetime import datetime, timezone

VERSION = "3.0 Multi-Scene Download"

ROOT = Path("airport_output")
SOURCE = ROOT / "airport_footage.json"
OUTPUT = ROOT / "downloaded_clips"

OUTPUT.mkdir(parents=True, exist_ok=True)

KEY = os.getenv("DVIDS_API_KEY", "").strip()
API = "https://api.dvidshub.net/asset"

MAX_BYTES = 250 * 1024 * 1024
MAX_TOTAL = 2500 * 1024 * 1024

SESSION = requests.Session()

TRUSTED_HOSTS = {
    "d34w7g4gy10iej.cloudfront.net"
}

report = {
    "version": VERSION,
    "channel": "Airport Crime Files Global",
    "episode": 1,
    "generated_at": datetime.now(
        timezone.utc
    ).isoformat(),
    "clips": [],
    "errors": [],
    "total_downloaded": 0,
    "total_bytes": 0,
    "review_status": "pending",
    "approved_for_publish": False,
    "automatic_publishing": False
}

REPORT = ROOT / "airport_downloads.json"


def save_report():

    report["total_downloaded"] = len(
        report["clips"]
    )

    REPORT.write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )


def trusted(url):

    p = urlparse(url)

    return (
        p.scheme == "https"
        and p.hostname in TRUSTED_HOSTS
        and p.path.lower().endswith(".mp4")
        and not p.username
        and not p.password
        and p.port in (None, 443)
    )


def number(value):

    try:
        return int(value or 0)
    except (ValueError, TypeError):
        return 0


def get_asset(asset_id):

    for attempt in range(3):

        try:

            response = SESSION.get(
                API,
                params={
                    "api_key": KEY,
                    "id": asset_id
                },
                timeout=45,
                allow_redirects=False
            )

            status = response.status_code

            print(
                "ASSET STATUS:",
                status,
                flush=True
            )

            if status == 200:

                asset = response.json().get(
                    "results", {}
                )

                if not isinstance(asset, dict):
                    raise RuntimeError(
                        "Invalid asset response"
                    )

                if asset.get("id") != asset_id:
                    raise RuntimeError(
                        "Unexpected asset ID"
                    )

                return asset

            if status not in (
                429, 500, 502, 503, 504
            ):
                raise RuntimeError(
                    f"Asset API rejected: {status}"
                )

        except requests.RequestException:

            if attempt == 2:
                raise RuntimeError(
                    "Asset connection failed"
                ) from None

        if attempt < 2:
            time.sleep(10 * (attempt + 1))

    raise RuntimeError(
        "Asset request failed"
    )


def choose_files(asset):

    options = []

    for item in asset.get("files", []):

        if not isinstance(item, dict):
            continue

        url = item.get("src", "")
        size = number(item.get("size"))

        if not trusted(url):
            continue

        if item.get("type") != "video/mp4":
            continue

        if not 0 < size <= MAX_BYTES:
            continue

        options.append(item)

    return sorted(
        options,
        key=lambda item: (
            min(number(item.get("height")), 1080),
            number(item.get("height")) <= 1080,
            number(item.get("bitrate"))
        ),
        reverse=True
    )


def inspect_video(path):

    result = subprocess.run([
        "ffprobe",
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries",
        "stream=codec_name,width,height:"
        "format=duration",
        "-of", "json",
        str(path)
    ], capture_output=True, text=True)

    if result.returncode != 0:
        raise RuntimeError(
            "Invalid video file"
        )

    data = json.loads(result.stdout)

    streams = data.get("streams", [])

    if not streams:
        raise RuntimeError(
            "No video stream"
        )

    stream = streams[0]

    duration = float(
        data.get("format", {}).get(
            "duration", 0
        )
    )

    if duration < 3:
        raise RuntimeError(
            "Video too short"
        )

    if number(stream.get("height")) < 360:
        raise RuntimeError(
            "Video quality too low"
        )

    return {
        "codec": stream.get("codec_name"),
        "width": stream.get("width"),
        "height": stream.get("height"),
        "duration": duration
    }


def download(url, target):

    temporary = target.with_suffix(".part")

    total = 0
    digest = hashlib.sha256()

    try:

        with SESSION.get(
            url,
            stream=True,
            timeout=(20, 120),
            allow_redirects=False
        ) as response:

            if response.status_code != 200:
                raise RuntimeError(
                    "Download rejected"
                )

            with temporary.open("wb") as file:

                for chunk in response.iter_content(
                    1024 * 1024
                ):

                    if not chunk:
                        continue

                    total += len(chunk)

                    if total > MAX_BYTES:
                        raise RuntimeError(
                            "File size limit exceeded"
                        )

                    if (
                        report["total_bytes"] + total
                        > MAX_TOTAL
                    ):
                        raise RuntimeError(
                            "Total size limit exceeded"
                        )

                    digest.update(chunk)
                    file.write(chunk)

        metadata = inspect_video(temporary)

        temporary.replace(target)

        return (
            total,
            digest.hexdigest(),
            metadata
        )

    finally:

        temporary.unlink(
            missing_ok=True
        )


def main():

    print("AIRPORT CRIME FILES GLOBAL")
    print("VERSION:", VERSION)

    if not KEY:
        raise RuntimeError(
            "Missing DVIDS_API_KEY"
        )

    if not SOURCE.exists():
        raise RuntimeError(
            "Missing airport_footage.json"
        )

    data = json.loads(
        SOURCE.read_text(
            encoding="utf-8"
        )
    )

    scenes = data.get("scenes", [])

    if len(scenes) != 10:
        raise RuntimeError(
            "Expected 10 scenes"
        )

    if sorted(
        int(s["scene"]) for s in scenes
    ) != list(range(1, 11)):
        raise RuntimeError(
            "Invalid scene numbering"
        )

    used = set()
    hashes = set()

    save_report()

    for scene in sorted(
        scenes,
        key=lambda s: int(s["scene"])
    ):

        scene_number = int(
            scene["scene"]
        )

        print(
            "DOWNLOADING SCENE:",
            scene_number,
            flush=True
        )

        candidates = []

        recommended = scene.get(
            "recommended_asset"
        )

        if recommended:
            candidates.append(recommended)

        candidates.extend(
            scene.get("candidates", [])
        )

        success = False
        attempted = set()

        for candidate in candidates:

            asset_id = candidate.get(
                "asset_id"
            )

            if not asset_id:
                continue

            if not asset_id.startswith("video:"):
                continue

            if asset_id in used:
                continue

            if asset_id in attempted:
                continue

            attempted.add(asset_id)

            target = OUTPUT / (
                f"scene_{scene_number:02d}.mp4"
            )

            try:

                asset = get_asset(asset_id)

                options = choose_files(asset)

                if not options:
                    raise RuntimeError(
                        "No trusted MP4 available"
                    )

                best = options[0]

                size, checksum, metadata = download(
                    best["src"],
                    target
                )

                if checksum in hashes:

                    target.unlink(
                        missing_ok=True
                    )

                    raise RuntimeError(
                        "Duplicate video content"
                    )

                used.add(asset_id)
                hashes.add(checksum)

                report["total_bytes"] += size

                report["clips"].append({
                    "scene": scene_number,
                    "asset_id": asset_id,
                    "file": target.name,
                    "title": asset.get("title"),
                    "url": asset.get("url"),
                    "credit": asset.get("credit"),
                    "description": asset.get(
                        "description"
                    ),
                    "copyright_policy":
                        "https://api.dvidshub.net/docs/copyright",
                    "sha256": checksum,
                    "size_bytes": size,
                    "width": metadata["width"],
                    "height": metadata["height"],
                    "duration": metadata["duration"],
                    "codec": metadata["codec"],
                    "download_verified": True,
                    "illustrative_only": True,
                    "license_verified": False,
                    "case_match_verified": False,
                    "footage_verified": False,
                    "approved_for_publish": False
                })

                save_report()

                print(
                    "SCENE COMPLETED:",
                    scene_number,
                    metadata["width"],
                    "x",
                    metadata["height"],
                    flush=True
                )

                success = True

                break

            except (
                RuntimeError,
                requests.RequestException,
                ValueError,
                OSError
            ) as error:

                report["errors"].append({
                    "scene": scene_number,
                    "asset_id": asset_id,
                    "error": type(error).__name__,
                    "message": (
                        str(error)
                        if isinstance(
                            error, RuntimeError
                        )
                        else "Download or validation failed"
                    )
                })

                save_report()

                print(
                    "CANDIDATE FAILED:",
                    asset_id,
                    flush=True
                )

                time.sleep(1)

        if not success:

            print(
                "NO VALID CLIP FOR SCENE:",
                scene_number,
                flush=True
            )

        time.sleep(1)

    save_report()

    print("================================")
    print(
        "DOWNLOADED:",
        report["total_downloaded"],
        "/ 10"
    )
    print("REPORT:", REPORT)
    print("MANUAL REVIEW REQUIRED")
    print("AUTOMATIC PUBLISHING DISABLED")
    print("================================")

    if report["total_downloaded"] != 10:
        raise RuntimeError(
            "Incomplete footage download"
        )

    print("SUCCESS: ALL 10 SCENES DOWNLOADED")


if __name__ == "__main__":
    main()
