"""Review page and approvals.

  python -m clipper.review <campaign-slug>                  build work/<campaign>/review.html and open it
  python -m clipper.review <campaign-slug> --set c1 approved
  python -m clipper.review <campaign-slug> --set c2 revise "start 2 seconds later, shorter headline"
  python -m clipper.review <campaign-slug> --set c3 rejected
  python -m clipper.review <campaign-slug> --export         copy approved clips to ready/<date>/ for posting

Statuses live in moments.json, so Claude can read your feedback and re-render.
"""
from __future__ import annotations

import datetime as dt
import html
import shutil
import sys
import webbrowser

from .common import ROOT, WORK, read_json, write_json

COLORS = {"approved": "#1f9d55", "revise": "#d68b00", "rejected": "#c0392b", "new": "#555"}


def build(slug: str) -> str:
    cdir = WORK / slug
    moments = read_json(cdir / "moments.json")
    cards = []
    for c in moments["clips"]:
        d = cdir / "clips" / c["id"]
        mp4 = d / f"{c['id']}.mp4"
        if not mp4.exists():
            continue
        check = read_json(d / "check.json") if (d / "check.json").exists() else {}
        post = (d / "post.txt").read_text(encoding="utf-8") if (d / "post.txt").exists() else ""
        status = c.get("status", "new")
        probs = "".join(f"<li class=bad>{html.escape(p)}</li>" for p in check.get("problems", []))
        notes = "".join(f"<li>{html.escape(p)}</li>" for p in check.get("notes", []))
        fb = f"<p><b>Your feedback:</b> {html.escape(c.get('feedback', ''))}</p>" if c.get("feedback") else ""
        cards.append(f"""
<div class=card>
  <video src="clips/{c['id']}/{c['id']}.mp4" controls preload=metadata></video>
  <div class=meta>
    <h2>{c['id']} <span class=st style="background:{COLORS.get(status, '#555')}">{status}</span></h2>
    <p class=hl>{html.escape(c.get('headline', ''))}</p>
    <p>{check.get('seconds', '?')} s · layout: {c.get('layout', 'blackbar')} · from {html.escape(c.get('source', ''))} at {c.get('start')}s</p>
    <p><i>{html.escape(c.get('why', ''))}</i></p>
    <ul>{probs}{notes}</ul>{fb}
    <details><summary>Post text</summary><pre>{html.escape(post)}</pre></details>
    <p class=how>To decide, tell Claude: <code>approve {c['id']}</code> · <code>revise {c['id']}: your note</code> · <code>reject {c['id']}</code></p>
  </div>
</div>""")
    page = f"""<!doctype html><meta charset=utf-8><title>Review: {html.escape(slug)}</title>
<style>
body{{font-family:system-ui,Segoe UI,Arial;background:#111;color:#eee;margin:24px}}
.card{{display:flex;gap:20px;background:#1c1c1c;border-radius:12px;padding:16px;margin:0 0 18px}}
video{{width:270px;height:480px;background:#000;border-radius:8px}}
.meta{{flex:1}} .hl{{font-size:20px;font-weight:700}} .st{{font-size:13px;padding:3px 8px;border-radius:6px;color:#fff;vertical-align:middle}}
.bad{{color:#ff7b6b}} pre{{white-space:pre-wrap;background:#000;padding:10px;border-radius:8px}} .how{{color:#9a9a9a}}
code{{background:#333;padding:1px 5px;border-radius:4px}}
</style>
<h1>Review: {html.escape(slug)} <small style="color:#888">({len(cards)} clips, {dt.datetime.now():%d %b %H:%M})</small></h1>
{''.join(cards) or '<p>No rendered clips yet.</p>'}
"""
    out = cdir / "review.html"
    out.write_text(page, encoding="utf-8")
    return str(out)


def set_status(slug: str, cid: str, status: str, note: str = "") -> None:
    p = WORK / slug / "moments.json"
    m = read_json(p)
    for c in m["clips"]:
        if c["id"] == cid:
            c["status"] = status
            if note:
                c["feedback"] = note
            write_json(p, m)
            print(f"{cid} -> {status}")
            return
    sys.exit(f"No clip {cid} in {slug}")


def export(slug: str) -> None:
    cdir = WORK / slug
    m = read_json(cdir / "moments.json")
    dest = ROOT / "ready" / dt.date.today().isoformat()
    dest.mkdir(parents=True, exist_ok=True)
    n = 0
    for c in m["clips"]:
        if c.get("status") != "approved":
            continue
        d = cdir / "clips" / c["id"]
        name = f"{slug}_{c['id']}"
        shutil.copy2(d / f"{c['id']}.mp4", dest / f"{name}.mp4")
        shutil.copy2(d / "post.txt", dest / f"{name}.txt")
        n += 1
    print(f"{n} approved clip(s) copied to {dest}")


def main(argv: list[str]) -> None:
    if not argv:
        sys.exit(__doc__)
    slug = argv[0]
    if "--set" in argv:
        i = argv.index("--set")
        set_status(slug, argv[i + 1], argv[i + 2], argv[i + 3] if len(argv) > i + 3 else "")
        build(slug)
    elif "--export" in argv:
        export(slug)
    else:
        path = build(slug)
        print(f"Review page: {path}")
        if "--no-open" not in argv:
            webbrowser.open(f"file:///{path}")


if __name__ == "__main__":
    main(sys.argv[1:])
