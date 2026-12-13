"""Speech-to-text with word timings, using Groq's free Whisper API.

Your laptop only extracts a small audio file; the heavy work happens on Groq.

Usage:
  python -m clipper.transcribe <campaign-slug>            (every video in sources/)
  python -m clipper.transcribe <campaign-slug> <file.mp4>  (one video)

Writes, per video, into work/<campaign>/transcripts/:
  <name>.json  every word with start/end seconds (used for captions)
  <name>.txt   readable transcript with [mm:ss] timestamps (used to pick moments)
"""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

import requests

from .common import WORK, load_config, need, probe, run, write_json

CHUNK_SECONDS = 20 * 60  # 20 min of 16 kHz mono audio at 32 kbps is about 5 MB


def stamp(t: float) -> str:
    t = int(t)
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60:02d}:{t % 60:02d}"


def groq_transcribe(audio: Path, cfg: dict) -> dict:
    if not cfg.get("groq_api_key"):
        sys.exit("No Groq key. Put it in config.json as \"groq_api_key\" (free at https://console.groq.com/keys).")
    for attempt in range(5):
        with open(audio, "rb") as f:
            r = requests.post(
                "https://api.groq.com/openai/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {cfg['groq_api_key']}"},
                files={"file": (audio.name, f, "audio/mpeg")},
                data={
                    "model": cfg["groq_model"],
                    "response_format": "verbose_json",
                    "timestamp_granularities[]": ["word", "segment"],
                    "language": "en",
                },
                timeout=600,
            )
        if r.status_code == 429:  # free-tier rate limit: wait and retry
            wait = int(r.headers.get("retry-after", 30)) + 5
            print(f"  Groq rate limit, waiting {wait}s ...")
            time.sleep(wait)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError("Groq kept rate-limiting; try again later.")


def transcribe_file(video: Path, out_dir: Path, cfg: dict) -> None:
    out_json = out_dir / f"{video.stem}.json"
    if out_json.exists():
        print(f"  already done: {video.name}")
        return
    info = probe(video)
    if not info["has_audio"]:
        print(f"  no audio track, skipped: {video.name}")
        return
    words, segments = [], []
    with tempfile.TemporaryDirectory() as tmp:
        start = 0.0
        while start < info["duration"]:
            part = Path(tmp) / f"part_{int(start)}.mp3"
            run([need("ffmpeg"), "-v", "error", "-y", "-ss", str(start), "-t", str(CHUNK_SECONDS), "-i", str(video),
                 "-vn", "-ac", "1", "-ar", "16000", "-b:a", "32k", str(part)])
            print(f"  transcribing {stamp(start)} - {stamp(min(start + CHUNK_SECONDS, info['duration']))} ...")
            res = groq_transcribe(part, cfg)
            for w in res.get("words", []):
                words.append({"w": w["word"].strip(), "s": round(w["start"] + start, 2), "e": round(w["end"] + start, 2)})
            for s in res.get("segments", []):
                segments.append({"s": round(s["start"] + start, 2), "e": round(s["end"] + start, 2), "text": s["text"].strip()})
            start += CHUNK_SECONDS
    write_json(out_json, {"video": video.name, "duration": info["duration"], "words": words, "segments": segments})
    lines = [f"[{stamp(s['s'])}] {s['text']}" for s in segments]
    (out_dir / f"{video.stem}.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"  saved {len(words)} words -> {out_json.name}")


def main(argv: list[str]) -> None:
    if not argv:
        sys.exit(__doc__)
    cfg = load_config()
    base = WORK / argv[0]
    out_dir = base / "transcripts"
    out_dir.mkdir(parents=True, exist_ok=True)
    videos = [Path(argv[1])] if len(argv) > 1 else sorted(
        p for p in (base / "sources").rglob("*") if p.suffix.lower() in {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
    )
    for v in videos:
        print(f"Transcribing {v.name}")
        transcribe_file(v, out_dir, cfg)


if __name__ == "__main__":
    main(sys.argv[1:])
