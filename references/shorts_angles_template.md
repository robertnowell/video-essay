# Shorts Angles Template (packages.md schema)

The schema for `episodes/<NNN-slug>/packages.md` in the shorts-first flow (video-essay SKILL v4.0+).

This **replaces** the long-form packages schema (with thesis, working title, thumbnail brief). Each angle is now scoped to a SHORT — not a 10-minute essay. The 1-of-3 winner is picked by real viewers in 24 hours, not an LLM.

---

## File format

```markdown
---
episode: <NNN>
slug: <slug>
created: <YYYY-MM-DD>
flow_version: v4.0
winner: null         # set post-24h by analyze_shorts.py: A | B | C
judged_by: null      # audience | manual_override
viral_scores: null   # filled in by analyze_shorts.py
---

# Angle A — <short name>

**Core idea (1 sentence):**
The thesis compressed to what fits in 11–60 seconds. Concrete claim with at least one proper noun or number. If you can't state the angle in one sentence, it's not ready.

**Hook concept:**
The 1.7-second promise that would stop a thumb. What does the on-screen text say in the first 3 seconds? What violates expectation? What makes a scrolling viewer pause?

**First-frame concept:**
One sentence describing the visually anomalous first frame. NOT a "hey guys" face-shot, NOT a logo, NOT black. The peak surprise. Subject + composition + mood.

**Length strategy:** loop-maximized | watch-maximized
- `loop-maximized`: 11–25 seconds. Optimize for replay count and sub-25s completion.
- `watch-maximized`: 40–60 seconds. Optimize for absolute watch time. Only use if you have storytelling/mechanism-reveal content.
- **NEVER 25–40 seconds** (Bible's "death zone").

**Loop technique:** visual-match-cut | narrative-callback | audio-continuity | cliffhanger-reversal | open-question-close
- One of these five MUST be specified. The judge will check that the script implements it.

**Payoff concept:**
What the last frame shows. The "satisfied but surprised" moment. The biggest punchline / twist / emotional beat lands here. NO trailing second.

**Cover concept:**
One sentence describing the cover image used on profile grids / browse / Search. Visual subject + 2–5 word text overlay. The cover is NOT the first frame — they have different jobs:
- First frame wins mid-scroll with sound off (peak anomaly, no text required if visual is strong)
- Cover wins a side-by-side with 8 other thumbnails on a profile page (text overlay required, legible at 120px)

**Why this angle has its own short:**
1–2 sentences. What does a viewer learn from THIS angle that they wouldn't from B or C? If three angles are too similar, they're variants — not three angles.

**Research anchors:**
2–4 bullet points citing specific Tier 1/2 sources from `research_angles.md`. If you can't ground the angle in real material, drop it.

---

# Angle B — <short name>

(same structure)

---

# Angle C — <short name>

(same structure)
```

---

## Schema notes

### What's gone from the old (long-form) schema

- ❌ `Working title:` — titles only matter for YouTube Shorts Search (a small fraction of distribution). The first frame and the cover do the click work for Shorts/Reels/TikTok.
- ❌ `Thumbnail brief:` — replaced by `First-frame concept:` (in-feed) and `Cover concept:` (profile/browse). Two artifacts, two jobs.
- ❌ `Why this might click:` — replaced by `Why this angle has its own short:` which forces you to articulate the variance across A/B/C, not the merit of one alone.
- ❌ `Thesis:` — for shorts, the thesis IS the core idea, no expansion.

### What's required vs optional

**Required for every angle (judge will hard-fail if missing):**
- Core idea, hook concept, first-frame concept, length strategy, loop technique, payoff concept, cover concept

**Strongly recommended:**
- Research anchors (drives factual grounding; the Bible doesn't override the anti-slop rule)
- Why-this-angle text (forces meaningful angle separation)

### Tiebreakers when the audience picks

If `analyze_shorts.py` returns near-equal scores between two angles (within 5%), the tiebreaker order is:
1. VVSA / completion (retention velocity)
2. Sends per reach (Reels) / shares (Shorts)
3. Avg watch time (absolute)
4. Total cross-platform views (last resort)

---

## Worked example

```markdown
---
episode: 005
slug: caffeine-half-life
created: 2026-04-15
flow_version: v4.0
winner: null
judged_by: null
viral_scores: null
---

# Angle A — The 5 PM Coffee Killer

**Core idea (1 sentence):** Caffeine has a 5-hour half-life, so the latte you drink at 3 PM is still hitting you with 50 mg at 8 PM and 25 mg at midnight.

**Hook concept:** "Your 3 PM coffee is still in your bloodstream when you go to bed."

**First-frame concept:** A single overhead shot of a coffee cup on a desk with a clock face superimposed showing 3:00, the second hand frozen mid-tick. Dramatic side-light, deep shadow.

**Length strategy:** loop-maximized

**Loop technique:** visual-match-cut

**Payoff concept:** The same coffee cup, same overhead shot, but the clock now reads 3:00 AM and there's a tired hand reaching for it. Match-cut to the opening 3:00 PM frame.

**Cover concept:** Same coffee cup overhead with a thick yellow text overlay reading "STILL AWAKE" stamped diagonally. 3:4 for Reels, with the cup centered.

**Why this angle has its own short:** This frames caffeine as a sleep-stealer (relatable to anyone who can't fall asleep), not as a productivity hack. Angles B and C frame it differently (B: tolerance, C: comparison to other stimulants).

**Research anchors:**
- Caffeine half-life: 3–7 hours, mean ~5h, FDA caffeine factsheet
- Sleep-onset disruption: Drake et al. 2013, J Clin Sleep Med (caffeine 6h before bed reduces sleep by 1h)
- 50% of US adults consume caffeine after 2 PM (NHANES 2017–2020)

---

# Angle B — Tolerance Is a Lie

(same structure)

---

# Angle C — Caffeine vs Cocaine

(same structure)
```

This is what each angle looks like in production: short, surgical, no padding, every field load-bearing for downstream automation.
