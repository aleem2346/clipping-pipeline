"""Track posted clips, their views and estimated earnings.

  python -m clipper.track add <campaign-slug> <clip-id> <platform> <post-url>
  python -m clipper.track views <post-url> <views>        (type views in by hand, e.g. for Instagram)
  python -m clipper.track update                            fetch fresh view counts where possible, write reports/tracker.md

Estimated earnings use the campaign's rate, minimum and maximum from the latest scan,
minus the platform's 10% fee. The real number is what Content Rewards shows.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import sys

from .common import REPORTS, ROOT

LEDGER = ROOT / "posts.csv"
FIELDS = ["posted", "campaign", "clip", "platform", "url", "views", "checked", "campaign_id"]
FEE = 0.10


def load() -> list[dict]:
    if not LEDGER.exists():
        return []
    with open(LEDGER, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save(rows: list[dict]) -> None:
    with open(LEDGER, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def latest_scan() -> dict:
    scans = sorted(REPORTS.glob("scan-*.json"))
    rows = []
    for s in scans:  # later scans overwrite earlier ones
        rows += json.loads(s.read_text(encoding="utf-8"))
    return {r["id"]: r for r in rows}


def fetch_views(url: str) -> int | None:
    try:
        import yt_dlp

        with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True}) as y:
            info = y.extract_info(url, download=False)
        return info.get("view_count")
    except Exception:
        return None


def earn(views: int, camp: dict | None) -> float:
    if not camp or not camp.get("rate_per_1k"):
        return 0.0
    rate = max(camp["rate_per_1k"])
    mn = max(camp.get("min_per_clip") or [0])
    mx = max(camp.get("max_per_clip") or [0]) or 1e9
    gross = views / 1000 * rate
    if gross < mn:
        return 0.0
    return round(min(gross, mx) * (1 - FEE), 2)


def report(rows: list[dict]) -> None:
    scan = latest_scan()
    by_title = {r["title"]: r for r in scan.values()}
    lines = ["# Tracker", "", f"Updated {dt.datetime.now():%d %b %Y %H:%M}", "",
             "| Posted | Campaign | Clip | Platform | Views | Est. earnings | Link |", "|---|---|---|---|---|---|---|"]
    total = 0.0
    for r in sorted(rows, key=lambda r: r["posted"], reverse=True):
        camp = scan.get(r.get("campaign_id")) or by_title.get(r["campaign"])
        v = int(r["views"] or 0)
        e = earn(v, camp)
        total += e
        lines.append(f"| {r['posted']} | {r['campaign']} | {r['clip']} | {r['platform']} | {v:,} | ${e:.2f} | [open]({r['url']}) |")
    lines += ["", f"**Estimated total after fees: ${total:.2f}**", "",
              "Clips under the campaign minimum show $0. Content Rewards' dashboard has the real figures."]
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "tracker.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Estimated total: ${total:.2f}  (details in reports/tracker.md)")


def main(argv: list[str]) -> None:
    if not argv:
        sys.exit(__doc__)
    rows = load()
    if argv[0] == "add" and len(argv) >= 5:
        slug, clip, platform, url = argv[1:5]
        cid = ""
        mfile = ROOT / "work" / slug / "brief.json"
        if mfile.exists():
            cid = json.loads(mfile.read_text(encoding="utf-8")).get("campaign_id", "")
        rows.append({"posted": dt.date.today().isoformat(), "campaign": slug, "clip": clip, "platform": platform,
                     "url": url, "views": "0", "checked": "", "campaign_id": cid})
        save(rows)
        print("Added. Remember to also submit this link on Content Rewards.")
    elif argv[0] == "views" and len(argv) >= 3:
        for r in rows:
            if r["url"] == argv[1]:
                r["views"], r["checked"] = argv[2], dt.date.today().isoformat()
        save(rows)
        report(rows)
    elif argv[0] == "update":
        for r in rows:
            v = fetch_views(r["url"])
            if v is not None:
                r["views"], r["checked"] = str(v), dt.date.today().isoformat()
                print(f"{r['clip']} {r['platform']}: {v:,} views")
            else:
                print(f"{r['clip']} {r['platform']}: could not read views automatically (type them in with 'views')")
        save(rows)
        report(rows)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
