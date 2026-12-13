"""Turn the moments Claude picked into finished 9:16 clips.

Reads  work/<campaign>/moments.json   (written by Claude, format below)
       work/<campaign>/brief.json     (the campaign's rules, written by Claude)
Writes work/<campaign>/clips/<id>/<id>.mp4  + post.txt + check.json + hook.jpg

Usage:
  python -m clipper.render <campaign-slug>            render every clip not yet rendered
  python -m clipper.render <campaign-slug> c3 c5      (re)render only these clips

moments.json format:
{
  "clips": [
    {
      "id": "c1",
      "source": "sources/Episode 351 [abc].mp4",
      "start": 754.2, "end": 781.0,
      "layout": "blackbar",                 # blackbar | fullscreen | meme
      "headline": "Bro opened a $60,000 Pokémon box… 😭",
      "highlight": ["$60,000"],              # words drawn in yellow
      "headline_style": "bold",              # bold (mixed case) | impact (all caps)
      "captions": true,                      # word-by-word captions
      "crop_x": 0.5,                         # fullscreen only: 0 = left, 0.5 = centre, 1 = right
      "title": "Bro opened a $60,000 Pokémon box 😭 @SteveWillDoIt",
      "caption": "he really did it 😭 @stevewilldoit #stevewilldoit #funny",
      "why": "complete story, payoff in the first 2 seconds"
    }
  ]
}
"""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .common import FONTS, ROOT, WORK, emoji_font_path, load_config, need, probe, read_json, run, write_json

W, H = 1080, 1920
YELLOW = (255, 212, 0)
EMOJI_RE = re.compile(
    "([\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF‍️←-⇿⌀-⏿⬀-⯿]+)"
)

# ------------------------------------------------------------------ headline image (Pillow)


def _font(style: str, size: int) -> ImageFont.FreeTypeFont:
    if style == "impact":
        return ImageFont.truetype(str(FONTS / "Anton-Regular.ttf"), size)
    f = ImageFont.truetype(str(FONTS / "Montserrat-Variable.ttf"), size)
    f.set_variation_by_name("Black" if style == "bold" else "SemiBold")
    return f


class Painter:
    """Draws text with coloured emoji and highlighted words, wrapped to a width."""

    def __init__(self, cfg: dict, style: str, size: int):
        self.font = _font(style, size)
        self.size = size
        ep = emoji_font_path(cfg)
        self.emoji = None
        if ep:
            for s in (109, 128, 160, size):  # bitmap emoji fonts only load at fixed sizes
                try:
                    self.emoji = ImageFont.truetype(ep, s)
                    self.emoji_px = s
                    break
                except OSError:
                    continue

    def _runs(self, word: str):
        for part in EMOJI_RE.split(word):
            if part:
                yield part, bool(EMOJI_RE.fullmatch(part))

    def _run_width(self, text: str, is_emoji: bool) -> int:
        if is_emoji:
            return int(self.size * 1.15) * len([c for c in text if c not in "‍️"]) if self.emoji else 0
        return int(self.font.getlength(text))

    def word_width(self, word: str) -> int:
        return sum(self._run_width(t, e) for t, e in self._runs(word))

    def draw_word(self, img: Image.Image, x: int, y: int, word: str, fill, stroke: int, stroke_fill) -> int:
        d = ImageDraw.Draw(img)
        for text, is_emoji in self._runs(word):
            if is_emoji:
                if not self.emoji:
                    continue
                for ch in [c for c in text if c not in "‍️"]:
                    tile = Image.new("RGBA", (self.emoji_px * 2, self.emoji_px * 2), (0, 0, 0, 0))
                    ImageDraw.Draw(tile).text((0, 0), ch, font=self.emoji, embedded_color=True)
                    bbox = tile.getbbox()
                    if bbox:
                        tile = tile.crop(bbox)
                        side = int(self.size * 1.05)
                        tile = tile.resize((side, int(side * tile.height / tile.width)), Image.LANCZOS)
                        img.alpha_composite(tile, (x, y + int(self.size * 0.12)))
                    x += int(self.size * 1.15)
            else:
                d.text((x, y), text, font=self.font, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
                x += int(self.font.getlength(text))
        return x


def headline_png(text: str, highlight: list[str], style: str, mode: str, cfg: dict, out: Path, max_w: int = 980) -> tuple[int, int]:
    """mode: 'dark' (white text for black bars), 'outline' (white + thick black outline), 'light' (black text on white)."""
    if style == "impact":
        text = text.upper()
    size = 74 if mode != "light" else 54
    if len(text) > 60:
        size = int(size * 0.85)
    p = Painter(cfg, style if mode != "light" else "semibold", size)
    hl = {re.sub(r"[^\w$%]", "", h).lower() for phrase in highlight for h in phrase.split()}
    space = int(p.font.getlength(" "))
    lines, cur, cur_w = [], [], 0
    for word in text.split():
        ww = p.word_width(word)
        if cur and cur_w + space + ww > max_w:
            lines.append((cur, cur_w))
            cur, cur_w = [], 0
        cur_w = ww if not cur else cur_w + space + ww
        cur.append(word)
    if cur:
        lines.append((cur, cur_w))
    line_h = int(size * 1.22)
    img = Image.new("RGBA", (W, line_h * len(lines) + 30), (0, 0, 0, 0))
    y = 10
    for words, lw in lines:
        x = 40 if mode == "light" else (W - lw) // 2
        for word in words:
            key = re.sub(r"[^\w$%]", "", word).lower()
            if mode == "light":
                fill, stroke, sfill = (20, 20, 20), 0, None
            else:
                fill = YELLOW if key and key in hl else (255, 255, 255)
                stroke, sfill = (7, (0, 0, 0)) if mode == "outline" else (2, (0, 0, 0))
            x = p.draw_word(img, x, y, word, fill, stroke, sfill) + space
        y += line_h
    img.save(out)
    return img.size


# ------------------------------------------------------------------ word-by-word captions (ASS)


def _ass_time(t: float) -> str:
    t = max(t, 0)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{int(t % 60):02d}.{int(round((t % 1) * 100)) % 100:02d}"


def captions_ass(words: list[dict], start: float, end: float, y: int, out: Path) -> int:
    ws = [w for w in words if w["s"] >= start - 0.05 and w["e"] <= end + 0.3 and w["w"].strip()]
    # Group into chunks of up to 3 words; break on punctuation or pauses.
    chunks, cur = [], []
    for i, w in enumerate(ws):
        cur.append(w)
        gap = ws[i + 1]["s"] - w["e"] if i + 1 < len(ws) else 9
        if len(cur) >= 3 or re.search(r"[.,!?;:]$", w["w"]) or gap > 0.35 or sum(len(x["w"]) for x in cur) > 14:
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Anton,104,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,1,0,1,7,3,5,40,40,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for ch in chunks:
        for j, w in enumerate(ch):
            s = w["s"] - start
            e = (ch[j + 1]["s"] if j + 1 < len(ch) else w["e"] + 0.15) - start
            parts = []
            for k, x in enumerate(ch):
                word = re.sub(r"[^\w'$%?!\-]", "", x["w"]).upper()
                parts.append("{\\c&H00D4FF&}" + word + "{\\c&HFFFFFF&}" if k == j else word)
            lines.append(f"Dialogue: 0,{_ass_time(s)},{_ass_time(e)},Cap,,0,0,0,,{{\\pos({W // 2},{y})}}{' '.join(parts)}")
    out.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")
    return len(chunks)


# ------------------------------------------------------------------ one clip


def rel(p: Path) -> str:
    """ffmpeg filter paths: relative to ROOT with forward slashes (avoids Windows 'C:' escaping)."""
    return p.resolve().relative_to(ROOT).as_posix()


def render_clip(cdir: Path, clip: dict, brief: dict, cfg: dict) -> dict:
    ffmpeg = need("ffmpeg")
    cid = clip["id"]
    out_dir = cdir / "clips" / cid
    out_dir.mkdir(parents=True, exist_ok=True)
    src = cdir / clip["source"]
    info = probe(src)
    start, end = float(clip["start"]), float(clip["end"])
    dur = end - start
    layout = clip.get("layout", "blackbar")
    if layout == "blackbar" and info["height"] > info["width"]:
        layout = "fullscreen"  # source is already vertical
    style = clip.get("headline_style", "bold")
    headline = clip.get("headline", "").strip()

    # --- video geometry
    if layout == "blackbar":
        vh = int(round(W * info["height"] / info["width"] / 2) * 2)
        vtop = (H - vh) // 2 + 60
        vf = f"[0:v]scale={W}:{vh},setsar=1,pad={W}:{H}:0:{vtop}:black[base]"
        cap_y = min(vtop + vh - 110, H - 300)
        hmode, head_bottom = "dark", vtop - 30
    elif layout == "fullscreen":
        cx = float(clip.get("crop_x", 0.5))
        vf = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,"
              f"crop={W}:{H}:(iw-{W})*{cx}:(ih-{H})/2,setsar=1[base]")
        cap_y, hmode, head_bottom = 1280, "outline", None
    elif layout == "meme":
        vh = int(round(1000 * info["height"] / info["width"] / 2) * 2)
        vtop = 560
        vf = f"[0:v]scale=1000:{vh},setsar=1,pad={W}:{H}:40:{vtop}:white[base]"
        cap_y, hmode, head_bottom = vtop + vh - 90, "light", None
    else:
        raise ValueError(f"unknown layout {layout}")

    inputs = ["-ss", f"{start:.2f}", "-t", f"{dur:.2f}", "-i", str(src)]
    chain, last = [vf], "base"

    # --- headline
    if headline:
        png = out_dir / "headline.png"
        hw, hh = headline_png(headline, clip.get("highlight", []), style, hmode, cfg, png)
        if layout == "blackbar":
            hy = max(head_bottom - hh, 40)
        elif layout == "fullscreen":
            hy = 230
        else:
            hy = 560 - hh - 20
        inputs += ["-i", str(png)]
        chain.append(f"[{last}][1:v]overlay=0:{hy}[h]")
        last = "h"

    # --- captions
    words = []
    tjson = cdir / "transcripts" / (Path(clip["source"]).stem + ".json")
    if clip.get("captions", layout != "meme") and tjson.exists():
        words = read_json(tjson)["words"]
    n_caps = 0
    if words:
        ass = out_dir / "captions.ass"
        n_caps = captions_ass(words, start, end, cap_y, ass)
        if n_caps:
            chain.append(f"[{last}]subtitles='{rel(ass)}':fontsdir='{rel(FONTS)}'[c]")
            last = "c"
    chain.append(f"[{last}]fps=30,format=yuv420p[vout]")

    # --- audio: voice levelled; optional quiet music bed only if the brief allows it
    a_chain = "[0:a]loudnorm=I=-14:TP=-1.5:LRA=11[aout]" if info["has_audio"] else None
    music = clip.get("music")
    if music and brief.get("music") == "allowed" and info["has_audio"]:
        idx = inputs.count("-i")
        inputs += ["-stream_loop", "-1", "-i", str(cdir / music)]
        a_chain = (f"[0:a]loudnorm=I=-14:TP=-1.5:LRA=11[v0];[{idx}:a]volume={cfg['music_volume_db']}dB[m0];"
                   f"[v0][m0]amix=inputs=2:duration=first:dropout_transition=0[aout]")

    mp4 = out_dir / f"{cid}.mp4"
    cmd = [ffmpeg, "-v", "error", "-y", *inputs, "-filter_complex", ";".join(chain + ([a_chain] if a_chain else [])),
           "-map", "[vout]"]
    cmd += ["-map", "[aout]"] if a_chain else []
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
            "-t", f"{dur:.2f}", "-movflags", "+faststart", rel(mp4)]
    run(cmd, cwd=ROOT)
    run([ffmpeg, "-v", "error", "-y", "-ss", "0.6", "-i", rel(mp4), "-frames:v", "1", "-vf", "scale=360:-2",
         rel(out_dir / "hook.jpg")], cwd=ROOT)

    write_post(out_dir, clip, brief)
    check = quality_check(mp4, clip, brief, n_caps)
    write_json(out_dir / "check.json", check)
    return check


# ------------------------------------------------------------------ post text + rules check


def write_post(out_dir: Path, clip: dict, brief: dict) -> None:
    tags = " ".join(brief.get("required_tags", []))
    title = clip.get("title") or clip.get("headline", "")
    caption = clip.get("caption") or title
    for t in brief.get("required_tags", []):
        if t.lower() not in caption.lower():
            caption += f" {t}"
    yt_title = title if len(title) <= 100 else title[:97] + "..."
    text = (
        f"=== YouTube Shorts ===\nTitle:\n{yt_title}\n\nDescription:\n{caption}\n{brief.get('extra_description', '')}\n\n"
        f"=== TikTok / Instagram / X ===\n{caption}\n\n"
        f"Required tags: {tags or '(none)'}\nRequired mentions: {', '.join(brief.get('required_mentions', [])) or '(none)'}\n"
        f"Why this moment: {clip.get('why', '')}\n"
    )
    (out_dir / "post.txt").write_text(text, encoding="utf-8")


def quality_check(mp4: Path, clip: dict, brief: dict, n_caps: int) -> dict:
    info = probe(mp4)
    problems, notes = [], []
    lo, hi = brief.get("min_seconds", 8), brief.get("max_seconds", 60)
    if not lo <= info["duration"] <= hi:
        problems.append(f"length {info['duration']:.0f}s is outside the campaign's {lo}-{hi}s")
    if (info["width"], info["height"]) != (W, H):
        problems.append(f"size is {info['width']}x{info['height']}, expected {W}x{H}")
    text = (clip.get("title", "") + " " + clip.get("caption", "")).lower()
    for m in brief.get("required_mentions", []):
        if m.lower() not in text:
            problems.append(f"title/caption is missing required mention {m}")
    if not info["has_audio"]:
        problems.append("clip has no sound")
    if clip.get("captions", True) and clip.get("layout") != "meme" and not n_caps:
        notes.append("no captions (no transcript found for this source)")
    if len(clip.get("headline", "")) > 90:
        notes.append("headline is long; under 60 characters reads better")
    if clip.get("music") and brief.get("music") != "allowed":
        problems.append("music was requested but the campaign does not allow added music, so it was left out")
    return {"id": clip["id"], "seconds": round(info["duration"], 1), "ok": not problems, "problems": problems, "notes": notes}


def main(argv: list[str]) -> None:
    if not argv:
        sys.exit(__doc__)
    cfg = load_config()
    cdir = WORK / argv[0]
    moments = read_json(cdir / "moments.json")
    brief = read_json(cdir / "brief.json") if (cdir / "brief.json").exists() else {}
    only = set(argv[1:])
    for clip in moments["clips"]:
        mp4 = cdir / "clips" / clip["id"] / f"{clip['id']}.mp4"
        if only and clip["id"] not in only:
            continue
        if not only and mp4.exists():
            continue
        if clip.get("status") == "rejected":
            continue
        print(f"Rendering {clip['id']}: {clip.get('headline', '')[:60]}")
        try:
            res = render_clip(cdir, clip, brief, cfg)
            print("   OK" if res["ok"] else f"   PROBLEMS: {'; '.join(res['problems'])}")
        except Exception as e:
            print(f"   FAILED: {e}")
    print("Done. Next: python -m clipper.review " + argv[0])


if __name__ == "__main__":
    main(sys.argv[1:])
