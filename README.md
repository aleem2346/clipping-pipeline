# Clipping pipeline

A small tool, run by Claude Code on your laptop, that:

1. **Scans** Content Rewards every day for campaigns that pay for viewers from any country, are fresh,
   and aren't crowded (`reports/scan-<date>.md`)
2. **Downloads** a campaign's footage once you've joined it
3. **Transcribes** it with word timings (free Groq service; your laptop does very little)
4. Lets **Claude pick the best moments** using the research playbook (`playbook/PLAYBOOK.md`)
5. **Renders** finished 9:16 clips in the three layouts that win (black-bar headline, full-screen speaker,
   meme), with word-by-word captions
6. Shows a **review page**: you approve, ask for a change, or reject
7. Puts approved clips + ready-to-paste titles/captions in `ready/<date>/` for posting
8. **Tracks** views and estimated earnings (`reports/tracker.md`)

You do by hand (about 1 hour a day): join campaigns, review clips, upload, and paste links into
Content Rewards. Those steps stay manual on purpose: automating them breaks the platforms' rules.

## One-time setup on Windows (Claude Code can do this for you)

Open Claude Code on your laptop and say:

> Clone https://github.com/Aleem2346/clipping-pipeline into my Documents folder and set it up following README.md.

What gets installed:
1. **Python 3.12**: `winget install Python.Python.3.12`
2. **ffmpeg** (video engine): `winget install Gyan.FFmpeg`
3. Python packages: `pip install -r requirements.txt`
4. **Groq key** (free): sign up at https://console.groq.com/keys, create a key, then copy
   `config.example.json` to `config.json` and paste the key in. Never share this file or put it on GitHub.
5. Test: `python -m clipper.scan` should write `reports/scan-<today>.md`.

## Daily use

In Claude Code, inside this folder, say **"do today's run"**. Claude follows `CLAUDE.md`:
scan → you join campaigns and paste their rules → clips are made → you review → you post.

Useful phrases:
- "show me today's best campaigns"
- "make clips for Samham from these links: …"
- "approve c1 and c3, revise c2: start 2 seconds later"
- "how much have we earned this week?"

## Folders

| Folder | What's in it |
|---|---|
| `clipper/` | the tool's code |
| `playbook/` | rules for picking campaigns, moments, layouts and headlines (from the research) |
| `research/` | the data the playbook is based on (13 Dec 2026) |
| `reports/` | daily scans and the earnings tracker (stays on your laptop) |
| `work/` | footage, transcripts and rendered clips per campaign (stays on your laptop) |
| `ready/` | approved clips and post text, sorted by date |
| `assets/fonts` | caption fonts (open licence) |
| `assets/music` | royalty-free background tracks you add (optional) |
