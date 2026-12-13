"""Shared helpers: paths, settings, small utilities."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
REPORTS = ROOT / "reports"
FONTS = ROOT / "assets" / "fonts"

DEFAULT_CONFIG = {
    # Free key from https://console.groq.com/keys (used only for speech-to-text).
    "groq_api_key": "",
    "groq_model": "whisper-large-v3-turbo",
    # Categories the scanner treats as a good fit (case-insensitive substring match).
    "good_categories": [
        "comedy", "podcast", "entertainment", "music", "gaming", "streamer",
        "relationships", "documentary", "sports",
    ],
    # Categories we never touch.
    "blocked_categories": ["poker", "casino", "gambling", "finance", "trading", "crypto"],
    # Words in a campaign title/description that mean we skip it.
    "blocked_words": ["casino", "gamble", "betting", "stake.com", "poker", "crypto", "forex"],
    # Agencies whose campaigns always need mostly US/UK viewers (checked 13 Dec 2026).
    "restricted_brands": ["Reach"],
    "max_campaign_age_days": 5,
    "min_budget_left_usd": 1000,
    # Optional: path to an emoji font. Left empty, the right one is found automatically.
    "emoji_font": "",
    # Background music is OFF unless a campaign allows it. Volume in dB below the voice.
    "music_volume_db": -22,
}


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    p = ROOT / "config.json"
    if p.exists():
        cfg.update(json.loads(p.read_text(encoding="utf-8")))
    env_key = os.environ.get("GROQ_API_KEY")
    if env_key:
        cfg["groq_api_key"] = env_key
    return cfg


def slugify(text: str, maxlen: int = 40) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text[:maxlen] or "campaign"


def need(tool: str) -> str:
    path = shutil.which(tool)
    if not path:
        sys.exit(f"'{tool}' is not installed or not on PATH. See README.md > Setup.")
    return path


def run(cmd: list[str], cwd: Path | None = None, quiet: bool = True) -> subprocess.CompletedProcess:
    res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        tail = (res.stderr or "")[-2000:]
        raise RuntimeError(f"Command failed: {' '.join(cmd[:3])} ...\n{tail}")
    if not quiet:
        print(res.stdout)
    return res


def probe(path: Path) -> dict:
    out = run([need("ffprobe"), "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path)]).stdout
    info = json.loads(out)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    return {
        "duration": float(info["format"].get("duration", 0)),
        "width": int(v["width"]) if v else 0,
        "height": int(v["height"]) if v else 0,
        "has_audio": a is not None,
    }


def emoji_font_path(cfg: dict) -> str | None:
    if cfg.get("emoji_font") and Path(cfg["emoji_font"]).exists():
        return cfg["emoji_font"]
    for p in [
        r"C:\Windows\Fonts\seguiemj.ttf",
        "/System/Library/Fonts/Apple Color Emoji.ttc",
        "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",
        "/usr/share/fonts/noto/NotoColorEmoji.ttf",
    ]:
        if Path(p).exists():
            return p
    return None


def campaign_dir(slug: str) -> Path:
    d = WORK / slug
    for sub in ("sources", "transcripts", "clips"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    return d


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))
