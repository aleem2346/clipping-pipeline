"""Daily campaign scanner for Content Rewards.

Reads the public campaign board, opens every campaign page, works out
- pay rate, minimum and maximum per clip
- money left, clips approved, clippers, average paid per approved clip
- country rules (Tier-1 pricing, "audience must be X% US/UK" rules, language-only campaigns)
- the campaign's current top clips (for reverse engineering)
then ranks the campaigns and writes a readable report.

Usage:  python -m clipper.scan
Output: reports/scan-YYYY-MM-DD.md  and  reports/scan-YYYY-MM-DD.json
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
import time

import requests

from .common import REPORTS, load_config, write_json

BASE = "https://contentrewards.com"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}

GEO_TEXT = re.compile(
    r"tier ?-?1|majority[- ]us|us\+uk|us/uk|united states|native english[- ]speaking|"
    r"\b\d{1,2}%\+? ?(?:of )?(?:us|uk|tier)|us audience|us viewers|usa only|us only|\bus ?\+ ?uk\b",
    re.I,
)
LANG_TEXT = re.compile(r"عرب|français|francais|\bfr\b|non-english|hablando|espa[nñ]ol|spanish|portugu|deutsch|nba france", re.I)


# ---------------------------------------------------------------- page parsing
def _flight(html: str) -> str:
    """Join the Next.js data chunks embedded in the page into one string."""
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html, flags=re.S)
    raw = "".join(chunks)
    try:
        return json.loads('"' + raw + '"')
    except Exception:
        return raw.encode().decode("unicode_escape", errors="ignore")


def _balanced(s: str, start: int) -> str | None:
    """Return the JSON object/array that starts at s[start] ('{' or '[')."""
    open_c = s[start]
    close_c = "}" if open_c == "{" else "]"
    depth, i, in_str, esc = 0, start, False, False
    while i < len(s):
        c = s[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c in "{[":
            depth += 1
        elif c in "}]":
            depth -= 1
            if depth == 0:
                return s[start : i + 1]
        i += 1
    return None


def _enclosing_object(s: str, pos: int) -> dict | None:
    """Find the smallest JSON object that contains position pos and parses."""
    j = pos
    while j > 0:
        j = s.rfind("{", 0, j)
        if j < 0:
            return None
        blob = _balanced(s, j)
        if blob and j + len(blob) > pos:
            try:
                return json.loads(blob)
            except Exception:
                pass
    return None


def _value_after(s: str, key: str):
    i = s.find(f'"{key}":')
    if i < 0:
        return None
    k = i + len(key) + 3
    if s[k] in "{[":
        blob = _balanced(s, k)
        try:
            return json.loads(blob) if blob else None
        except Exception:
            return None
    m = re.match(r'("(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?|true|false|null)', s[k:])
    return json.loads(m.group(1)) if m else None


def get(url: str, tries: int = 3) -> str:
    for n in range(tries):
        r = requests.get(url, headers=UA, timeout=40)
        if r.status_code == 200:
            return r.text
        time.sleep(3 * (n + 1))
    r.raise_for_status()
    return ""


def list_campaigns() -> list[dict]:
    d = _flight(get(f"{BASE}/c/discover"))
    found = {}
    for m in re.finditer(r'"budgetTotalRaw"', d):
        o = _enclosing_object(d, m.start())
        if o and o.get("id") and o.get("title"):
            found[o["id"]] = o
    return list(found.values())


def campaign_detail(cid: str) -> dict:
    html = get(f"{BASE}/c/campaigns/{cid}")
    d = _flight(html)
    # Restrict searches to the part of the page about THIS campaign where possible.
    anchor = d.find(f'"id":"{cid}"')
    own = d[max(0, anchor - 20000) : anchor + 20000] if anchor >= 0 else d
    out = {
        "payoutModel": _value_after(d, "payoutModel") or [],
        "minClipViews": _value_after(d, "minClipViews"),
        "tiers": None,
        "geoPriced": False,
        "description": "",
        "metrics": {},
        "topClips": [],
        "briefCounts": _value_after(d, "briefCounts") or {},
        "launchDate": "",
    }
    m = re.search(r'"geoPriced":(true|false),(?:"group":(?:null|\{[^{}]*\}),)?"id":"' + re.escape(cid), d)
    out["geoPriced"] = bool(m and m.group(1) == "true")
    pi = d.find('"payoutModel"')
    if pi >= 0 and '"tiers":[' in d[max(0, pi - 1500) : pi + 200]:
        ti = d.find('"tiers":[', max(0, pi - 1500))
        out["tiers"] = json.loads(_balanced(d, ti + 8) or "[]")
    desc = _value_after(own, "description")
    out["description"] = desc if isinstance(desc, str) else ""
    for mm in re.finditer(r'"metrics":\{"approvedSubmissionCount"', d):
        try:
            met = json.loads(_balanced(d, mm.start() + 10) or "{}")
        except Exception:
            continue
        if not out["metrics"] or isinstance(met.get("topClips"), list):
            out["metrics"] = met
        if isinstance(met.get("topClips"), list):
            break
    tc = out["metrics"].get("topClips")
    out["topClips"] = tc if isinstance(tc, list) else []
    ld = re.search(r'"launchDate":"([^"]+)"', own)
    out["launchDate"] = ld.group(1) if ld else ""
    return out


def external_rules(desc: str) -> dict:
    """Read the agency rules page some campaigns link to (e.g. reachclipping.com)."""
    m = re.search(r"https?://(?:www\.)?reachclipping\.com/[A-Za-z0-9_-]+", desc)
    if not m:
        return {}
    try:
        html = get(m.group(0), tries=1)
    except Exception:
        return {"url": m.group(0), "error": "could not open"}
    text = re.sub(r"<script.*?</script>|<style.*?</style>", "", html, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).replace("&#39;", "'")
    aud = re.search(r"Audience must[^.]*\.", text)
    mvr = re.search(r"Min Views \(MVR\) ([\d,]+)", text)
    return {"url": m.group(0), "audience_rule": aud.group(0) if aud else "", "min_views": mvr.group(1) if mvr else ""}


# ---------------------------------------------------------------- analysis
def analyse(card: dict, det: dict, cfg: dict) -> dict:
    title = card.get("title", "")
    desc = det["description"]
    cat = (card.get("category") or "").lower()
    pm = [p for p in det["payoutModel"] if isinstance(p, dict)]
    rates = sorted({p.get("rate", 0) / 100 for p in pm if p.get("rate")})
    mins = sorted({p.get("minPayout", 0) / 100 for p in pm})
    maxs = sorted({(p.get("maxPayout") or 0) / 100 for p in pm})
    met = det["metrics"]
    approved = met.get("approvedSubmissionCount") or 0
    spent = (met.get("budgetSpentCents") or 0) / 100
    clippers = met.get("creatorCount") or 0
    ext = external_rules(desc)

    reasons = []
    if det["tiers"]:
        reasons.append("pays only some countries on some platforms (Tier-1 pricing)")
    if det["geoPriced"]:
        reasons.append("pay changes by viewer country")
    if GEO_TEXT.search(desc) or GEO_TEXT.search(title):
        reasons.append("description asks for US/UK-type audience")
    if ext.get("audience_rule"):
        reasons.append(ext["audience_rule"])
    elif (card.get("brand") or "") in cfg["restricted_brands"]:
        reasons.append(f"{card.get('brand')} campaigns require 50%+ viewers from US/CA/UK/AU/NZ")
    if reasons:
        geo = "RESTRICTED"
    elif LANG_TEXT.search(title) or LANG_TEXT.search(desc[:300]):
        geo = "LANGUAGE"
    elif (det["briefCounts"] or {}).get("creatorRequirements"):
        geo = "CHECK"  # hidden requirement, only visible when logged in
        reasons.append("has a hidden creator requirement: read it after logging in")
    else:
        geo = "OPEN"

    launch = det["launchDate"] or ""
    try:
        age = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(launch.replace("Z", "+00:00"))).days
    except Exception:
        age = None

    blocked = any(b in cat for b in cfg["blocked_categories"]) or any(
        w in (title + " " + desc).lower() for w in cfg["blocked_words"]
    )
    good = any(g in cat for g in cfg["good_categories"])
    left = card.get("availableBudgetRaw") or 0
    per_clip = spent / approved if approved else 0

    # Score: higher is better. Simple and explainable on purpose.
    score = 0.0
    score += {"OPEN": 40, "CHECK": 20, "LANGUAGE": -100, "RESTRICTED": -60}[geo]
    score += 15 if good else -10
    score -= 100 if blocked else 0
    score -= 100 if card.get("type") == "pool" else 0  # prize pools: winners take most
    score += min(left / 1000, 20)  # up to +20 for budget left
    if age is not None:
        score += max(0, 15 - 3 * age)  # fresh campaigns first
    if approved:
        score += min(per_clip, 30) / 2  # proof that clips earn here
        score -= min(clippers / 50, 20)  # crowding
    if mins and max(mins) > 5:
        score -= 10  # needs many views before paying

    return {
        "id": card["id"],
        "title": title,
        "brand": card.get("brand"),
        "category": card.get("category"),
        "type": card.get("type"),
        "platforms": card.get("platforms"),
        "rate_per_1k": rates,
        "min_per_clip": mins,
        "max_per_clip": maxs,
        "min_views_needed": round(max(mins) / max(rates) * 1000) if rates and mins and max(rates) else None,
        "budget_left": round(left),
        "budget_total": round(card.get("budgetTotalRaw") or 0),
        "approved_clips": approved,
        "clippers": clippers,
        "paid_per_clip_avg": round(per_clip, 2),
        "launch": launch[:10],
        "age_days": age,
        "requires_application": card.get("requiresApplication"),
        "geo": geo,
        "geo_reasons": reasons,
        "blocked": blocked,
        "score": round(score, 1),
        "description": desc,
        "external_rules": ext,
        "top_clips": [
            {k: c.get(k) for k in ("platform", "totalViews", "title", "username", "postUrl", "videoUrl")}
            for c in det["topClips"][:6]
        ],
        "url": f"{BASE}/c/campaigns/{card['id']}",
    }


def money(x) -> str:
    return "/".join(f"${v:g}" for v in x) if isinstance(x, list) and x else "-"


def write_report(rows: list[dict], prev_ids: set[str]) -> str:
    today = dt.date.today().isoformat()
    good = [r for r in rows if r["geo"] in ("OPEN", "CHECK") and not r["blocked"] and r["type"] != "pool"]
    good.sort(key=lambda r: -r["score"])
    lines = [f"# Campaign scan {today}", ""]
    lines.append(f"Scanned {len(rows)} live campaigns. Open to any country: "
                 f"{sum(r['geo']=='OPEN' for r in rows)}, check hidden rule: {sum(r['geo']=='CHECK' for r in rows)}, "
                 f"restricted: {sum(r['geo']=='RESTRICTED' for r in rows)}, other language: {sum(r['geo']=='LANGUAGE' for r in rows)}.")
    lines += ["", "## Top picks (best first)", "",
              "| # | New? | Campaign | Category | Rate /1k | Min per clip (views) | Left | Clips / clippers | Avg paid per clip | Age | Country |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(good[:15], 1):
        new = "🆕" if r["id"] not in prev_ids else ""
        mv = f"{money(r['min_per_clip'])} ({r['min_views_needed']:,})" if r["min_views_needed"] else money(r["min_per_clip"])
        lines.append(
            f"| {i} | {new} | [{r['title'][:45]}]({r['url']}) | {r['category']} | {money(r['rate_per_1k'])} | {mv} | "
            f"${r['budget_left']:,} | {r['approved_clips']} / {r['clippers']} | ${r['paid_per_clip_avg']} | "
            f"{r['age_days']}d | {r['geo']} |"
        )
    lines += ["", "## What winning clips look like in the top 5", ""]
    for r in good[:5]:
        lines.append(f"### {r['title']}")
        lines.append(f"{r['description'][:400]}")
        for c in r["top_clips"][:4]:
            t = (c.get("title") or "").replace("\n", " ")[:120]
            lines.append(f"- **{c.get('totalViews', 0):,} views** on {c.get('platform')}: {t}")
        if r["geo_reasons"]:
            lines.append(f"- ⚠️ {'; '.join(r['geo_reasons'])}")
        lines.append("")
    lines += ["## Skipped because of country rules", ""]
    for r in rows:
        if r["geo"] == "RESTRICTED":
            lines.append(f"- {r['title'][:60]}: {'; '.join(r['geo_reasons'])[:160]}")
    return "\n".join(lines) + "\n"


def main() -> None:
    cfg = load_config()
    REPORTS.mkdir(exist_ok=True)
    print("Reading the campaign board...")
    cards = [c for c in list_campaigns() if (c.get("availableBudgetRaw") or 0) >= cfg["min_budget_left_usd"]]
    print(f"{len(cards)} campaigns with at least ${cfg['min_budget_left_usd']} left. Opening each one...")
    rows = []
    for n, c in enumerate(cards, 1):
        try:
            rows.append(analyse(c, campaign_detail(c["id"]), cfg))
        except Exception as e:  # one broken page should not stop the scan
            print(f"  skipped {c.get('title')}: {e}", file=sys.stderr)
        if n % 10 == 0:
            print(f"  {n}/{len(cards)}")
        time.sleep(0.5)

    prev = sorted(REPORTS.glob("scan-*.json"))
    prev_ids = {r["id"] for r in json.loads(prev[-1].read_text(encoding="utf-8"))} if prev else set()
    today = dt.date.today().isoformat()
    write_json(REPORTS / f"scan-{today}.json", rows)
    (REPORTS / f"scan-{today}.md").write_text(write_report(rows, prev_ids), encoding="utf-8")
    print(f"Done. Report: reports/scan-{today}.md")


if __name__ == "__main__":
    main()
