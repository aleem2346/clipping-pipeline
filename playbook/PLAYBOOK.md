# Clipping playbook

Everything here comes from real data: 78 live Content Rewards campaigns and 59 of their
top-earning clips, measured on 13 Dec 2026 (see `research/`). Update it as our own results come in.

## 1. Which campaigns to join

Join a campaign only if **all** of these hold:

1. **Country:** the scanner says `OPEN`. If it says `CHECK`, read the hidden requirement after
   logging in and join only if it asks for nothing about viewer countries.
   - Never join `RESTRICTED` campaigns while our accounts are mostly non-US viewers.
     All **Reach** campaigns (Jynxzi, IShowSpeed, Lacy, TJR, CORE GAMING, …) need 50%+ US/CA/UK/AU/NZ viewers.
   - Some campaigns pay **$0** for non-Tier-1 views on TikTok/YouTube and only pay everyone on Instagram.
2. **Fresh:** launched under ~3 days ago. Daily views on a campaign peak 1–3 days after launch,
   then fall sharply (Samham went from about 6.6k to 524k to 1.3M daily views in its first three days, then dropped).
3. **Money left:** at least $2,000 and not more than ~70% spent.
4. **Minimum per clip:** $1–$3 (1,000–3,000 views) is ideal. $10 (10k views) only for strong footage.
5. **Not crowded:** watch `avg paid per clip`. Under ~$3 means too many clippers (Freecash: $0.39).
6. **Entertaining source:** people, reactions, jokes, stories, surprises. Skip product ads and app promos.
7. **Never:** gambling, casino, poker, crypto, forex, trading, prize "pool" campaigns (winners take most).

## 2. Picking moments (Claude does this from the transcript)

A good moment is:
- **Complete**: one joke, one story or one reveal with its payoff. Never cut off the punchline.
- **Fast to start**: the interesting part starts within the first 1–2 seconds. Cut the build-up.
- **Understandable without context**: a stranger scrolling must get it.
- **15–35 seconds** (median of winners: 23 s). Podcasts and stories can run 30–50 s; quick reactions 8–20 s.
- About **one person + one surprising claim/action**: "he tried a jacket that inflates",
  "he says Eminem avoids podcasts", "his dad gives a room tour like a toddler".

Pick 2–3× more candidates than needed and rank them. Note why each one works (`why` field).

What gets views by niche (top clips 13 Dec 2026):
| Niche | What won |
|---|---|
| YouTuber/vlog (Samham, SteveWillDoIt) | absurd object or action, reaction 😭, 8–25 s |
| Streamers in real life (CoreBoys) | trying something new, funny reaction, 15–20 s |
| Comedy podcast (2B1C) | one complete story or one smart take, 25–50 s |
| Interview podcast (The Laboratory, It's Personal) | celebrity name + controversial claim, 17–37 s |
| Stand-up (Ben Bankas) | one joke with punchline, relatable topic, 17–48 s |
| Live music (Mumford) | best 15–30 s of the performance, no captions, meme layout |
| Nature/oddities (TerraGreen) | weird creature + question, "Part 3" series |

## 3. Layout (pick one per clip)

| Layout | When | Look |
|---|---|---|
| `blackbar` (default) | any landscape footage: podcasts, vlogs, streams | black bars, bold headline above the video, captions on the lower part of the video |
| `fullscreen` | one person talking, stand-up, already-vertical footage | speaker fills the screen (`crop_x` aims the crop), outlined headline at top, big captions |
| `meme` | music, performances, clips that need no captions | white background, one sentence of plain text, video below |

Measured from winners: 98% vertical 9:16; median 1.7 cuts per 10 s. Many top clips have **zero cuts**:
one continuous moment. Don't over-edit.

## 4. Headline (the text at the top)

Formula: **specific person/thing + surprising claim or action + one emoji** (😭 💀 😳 👀 🤯).
Highlight 1–2 key words in yellow (`highlight`). Under ~60 characters.

Real winners:
- "Bro opened a $60,000 Pokémon box… 😭" (133k views)
- "Nike made a jacket that INFLATES?! 😳" (75k)
- "BENZINO CALLS OUT EMINEM FOR AVOIDING BLACK PODCASTS" (34k)
- "He might be the smartest comedian in the world" (88k)
- "Men have EGOS, women have EMOTIONS." (23k)
- "She exposed his inner thoughts 😂" (46k)
- "Marcus Mumford and Chris Stapleton on one stage is what picture heaven sounding like" (exact wording, meme layout, 15 s, 177k)

Avoid: questions with no tension ("What do you think?"), vague hype ("INSANE!!!"), clickbait the clip
doesn't pay off, anything negative about the brand or creator (campaigns reject it).

## 5. Captions (word by word)

On for everything except music/meme clips. Big bold font, up to 3 words at a time, the spoken word in yellow.
The renderer does this automatically from the transcript.

## 6. Audio

- Voice is levelled to −14 LUFS (standard for Shorts/Reels/TikTok).
- **Background music bed:** about two-thirds of the winning clips never go fully quiet between sentences,
  and several podcast winners seem to have a quiet music bed added. Only add one if the brief allows
  added music: `"music": "allowed"` in brief.json and `"music": "music/<file>.mp3"` on the clip.
  Use royalty-free tracks only (e.g. YouTube Audio Library), kept about 22–24 dB under the voice.
- Many music campaigns require their **official sound**: those clips get no extra music, and the sound
  is attached in the TikTok/Instagram app when posting.

## 7. Title, caption, tags

- Title (YouTube) ≈ the headline, plus `@creator`. Under 100 characters.
- Caption: short reaction line + `@creator` + the campaign's required hashtags + 1–3 niche tags.
- Always include every tag/mention the brief requires. The renderer flags missing ones.

## 8. Accounts and posting

- One account theme per niche group (e.g. "funny moments": YouTubers, streamers, comedians).
  Campaigns reject clips posted on unrelated accounts.
- English captions and text only. Post at US evening hours (about 5–10 AM Pakistan time).
- No watermarks from editing apps. No reposting the same clip twice to one account.
- Submit each link on Content Rewards right after posting (some campaigns: within 30 minutes).
- Never buy views, use view bots, engagement groups or fake accounts. It means a permanent ban
  and forfeited earnings.

## 9. Money math

Earnings per clip = views ÷ 1,000 × rate, only if that reaches the campaign minimum, capped at the
campaign maximum, minus a 10% platform fee. Paid in weekly rounds after a few days' review, into Whop.
