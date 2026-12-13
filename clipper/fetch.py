"""Download a campaign's source footage into work/<campaign>/sources/.

Works with YouTube / Kick / Twitch VOD links, Google Drive files or folders,
Dropbox links, and plain local files.

Usage:
  python -m clipper.fetch <campaign-slug> <link-or-file> [<link-or-file> ...]
  python -m clipper.fetch samham https://www.youtube.com/watch?v=XXXX
  python -m clipper.fetch samham "https://drive.google.com/drive/folders/XXXX"

Only download footage that the campaign gives you permission to use.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

from .common import campaign_dir, write_json


def from_drive(url: str, dest: Path) -> None:
    import gdown

    if "/folders/" in url:
        gdown.download_folder(url=url, output=str(dest), quiet=False, use_cookies=False)
    else:
        gdown.download(url=url, output=str(dest) + "/", quiet=False, fuzzy=True)


def from_dropbox(url: str, dest: Path) -> None:
    import requests

    direct = url.replace("dl=0", "dl=1") if "dl=0" in url else url + ("&" if "?" in url else "?") + "dl=1"
    name = url.split("?")[0].rstrip("/").split("/")[-1] or "dropbox_download"
    with requests.get(direct, stream=True, timeout=60) as r:
        r.raise_for_status()
        with open(dest / name, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)


def from_video_site(url: str, dest: Path, section: str | None = None) -> None:
    import yt_dlp

    opts = {
        # 1080p is plenty for 9:16 output and keeps files small.
        "format": "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080]/b",
        "merge_output_format": "mp4",
        "outtmpl": str(dest / "%(title).80s [%(id)s].%(ext)s"),
        "noplaylist": True,
        "quiet": False,
    }
    if section:  # e.g. "02:42:00-04:50:00" for long streams: only download the part the campaign allows
        from yt_dlp.utils import download_range_func, parse_duration

        a, b = section.split("-")
        opts["download_ranges"] = download_range_func(None, [(parse_duration(a), parse_duration(b))])
        opts["force_keyframes_at_cuts"] = True
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])


def main(argv: list[str]) -> None:
    if len(argv) < 2:
        sys.exit(__doc__)
    slug, items = argv[0], argv[1:]
    section = None
    if "--section" in items:
        i = items.index("--section")
        section = items[i + 1]
        items = items[:i] + items[i + 2 :]
    dest = campaign_dir(slug) / "sources"
    for item in items:
        print(f"Getting {item} ...")
        if Path(item).exists():
            shutil.copy2(item, dest)
        elif "drive.google.com" in item:
            from_drive(item, dest)
        elif "dropbox.com" in item:
            from_dropbox(item, dest)
        else:
            from_video_site(item, dest, section)
    files = sorted(p.name for p in dest.iterdir() if p.suffix.lower() in {".mp4", ".mov", ".mkv", ".webm", ".m4v"})
    write_json(dest.parent / "sources.json", {"links": items, "files": files})
    print(f"Done. {len(files)} video file(s) in {dest}")


if __name__ == "__main__":
    main(sys.argv[1:])
