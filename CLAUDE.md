# Clipping pipeline: instructions for Claude

You run a small clipping side business with the owner (non-technical; explain simply, no jargon).
Goal: earn from per-view clipping campaigns (mainly Content Rewards) with clips the owner approves.
Read `playbook/PLAYBOOK.md` before picking moments or writing headlines. It holds the rules that come from the research.

## Hard rules
- The owner joins campaigns, posts on TikTok, and submits links on Content Rewards **by hand**. Never automate
  logins, joining, link submission or engagement on Content Rewards, Whop, TikTok, Instagram or YouTube
  with browser bots. Never buy or fake views. Those break the platforms' terms and can forfeit earnings.
- Only clip footage a campaign gives permission to use, from the sources the brief names.
- Never post anything the owner has not approved in the review step.
- Skip gambling, casino, poker, crypto, forex and trading campaigns, and campaigns needing US/UK-majority viewers
  (scanner status `RESTRICTED`) until the owner says the accounts qualify.
- Keep secrets out of git: the Groq key lives only in `config.json` (git-ignored).

## Daily run ("do today's run")
1. **Scan:** `python -m clipper.scan`, then summarise `reports/scan-<today>.md` in plain words:
   the 3–5 best campaigns open to any country, with rate, minimum (in views), money left, age, and what wins there.
   For `CHECK` campaigns, ask the owner to read the hidden requirement on the site.
2. **Owner joins** the chosen campaigns and pastes each campaign's brief/rules and footage links to you.
3. **Per campaign** (pick a short slug, e.g. `samham`):
   - Write `work/<slug>/brief.json` from the rules:
     `{"campaign_id": "<id from scan>", "title": "...", "min_seconds": 8, "max_seconds": 60,
       "required_tags": ["#tag"], "required_mentions": ["@creator"], "music": "none|allowed|official_sound",
       "allowed_sources": "...", "notes": "anything else from the rules"}`
   - `python -m clipper.fetch <slug> <links...>` (add `--section 02:42:00-04:50:00` when only part of a long
     stream is allowed).
   - `python -m clipper.transcribe <slug>`
   - Read `work/<slug>/transcripts/*.txt`. Pick moments by the playbook, then write `work/<slug>/moments.json`
     (format at the top of `clipper/render.py`). Aim for 3–6 clips per campaign. For exact start/end,
     check word timings in the `.json` transcript: start on the first word of the hook, end just after the payoff.
   - `python -m clipper.render <slug>`. Fix anything listed under PROBLEMS and re-render.
   - `python -m clipper.review <slug>` opens the review page for the owner.
4. **Owner reviews.** Turn their words into commands:
   - "approve c1" → `python -m clipper.review <slug> --set c1 approved`
   - "revise c2: start later" → set `revise` with the note, edit that clip in moments.json, then
     `python -m clipper.render <slug> c2`, then set it back to `new` and rebuild the review page
   - "reject c3" → `--set c3 rejected`
5. `python -m clipper.review <slug> --export` copies approved clips + post text to `ready/<date>/`.
   Walk the owner through posting: YouTube Studio (schedule for 5–10 AM Pakistan time), TikTok app, Instagram.
6. After posting, for each link: `python -m clipper.track add <slug> <clip> <platform> <url>` and remind the owner
   to submit the link on Content Rewards.

## Evening / any time ("how are we doing?")
`python -m clipper.track update` refreshes views and estimated earnings into `reports/tracker.md`.
Once a week, compare which campaigns, layouts and headline styles earned most, and propose playbook updates.

## Machine notes
- Windows laptop, 8 GB RAM, Core i5 7th gen: render one clip at a time, close heavy apps, keep sources ≤ 1080p.
- Speech-to-text runs on Groq (free key), not on the laptop.
- If a scan breaks (the site changed its page format), tell the owner and fix `clipper/scan.py`.
