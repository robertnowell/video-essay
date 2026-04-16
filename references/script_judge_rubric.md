# Script Judge Rubric — Retention Simulator + Prose Quality

## Guiding principle

A video essay script has two failure modes that a naive prose judge can't distinguish between:

1. **Prose failure** — banned phrases, ungrounded claims, broken quotes, vague thesis. Fixable by editing.
2. **Retention failure** — the writing is clean but viewers bounce at minute 1 because the opening didn't match the thumbnail, or bounce at minute 4 because nothing re-engaged them. Fixable by restructuring.

A good judge audits both. This rubric runs in two phases.

## Inputs the judge receives

- The drafted `script.md` (with [VISUAL: …] cues intact — the judge simulates the visual experience)
- `polish.md` — the locked thumbnail image and working title
- `research.md` — for factual grounding verification
- `references/style_guide.md` — for banned phrases
- `references/mrbeast_distillation.md` — for retention principles
- This rubric

---

## Phase A — Retention Simulation

This is the dominant phase. It simulates what a cold YouTube viewer actually experiences. The judge must walk the script as if watching it in real time.

### Step 1 — Expectation match (pass/fail gate)

Before reading the script, the judge does this:

1. Look at the thumbnail image. Read the working title. In one sentence, state what the viewer expects this video to be about.
2. Read only the first paragraph of narration (the cold open).
3. Ask: does the cold open deliver the thing the thumbnail + title promised? Specifically — within the first 60–90 seconds, is the viewer shown the reveal they clicked for?

**Pass** if the cold open delivers the core promise immediately. **Fail** if the first 90 seconds set up context, provide background, or throat-clear before getting to the promised reveal.

A fail here eliminates all other scoring. The script needs restructuring, not editing.

### Step 2 — Sentence-by-sentence retention walk (the danger points)

For the first 60 seconds of narration specifically, go sentence by sentence. At each sentence, ask: *"I am a cold viewer. Based on what I've heard so far, am I still watching, or would I click away?"*

Flag every sentence where the answer is "I'd click away." Reasons could include:
- Setup phrase with no payoff yet ("let's talk about…", "to understand this…")
- Throat-clearing ("this is a complicated topic…")
- Expectation mismatch (the thumbnail promised X, this sentence is about Y)
- No concrete detail yet, all framing
- Pace drop

Output: list of danger sentences with line numbers and the reason.

### Step 3 — Re-engagement audit (middle of video)

Identify the approximate minute-3 and minute-6 marks in the script (at ~150 wpm, minute 3 ≈ word 450, minute 6 ≈ word 900). Read what appears there.

For each region:
- Is there a "wait what" moment — a counterintuitive fact, direct primary-source quote, dramatic number, or structural reframe?
- Or is this region just more information of the same density as what came before?

**Pass** if both regions contain something that would make a drifting viewer lean back in. **Fail** (per region) if the region is flat continuation without a new hook.

For a flat region, suggest what kind of re-engagement could land there (pulling from the research: a direct quote, a specific horror story, an industry-insider admission).

### Step 4 — Dull-moment paragraph-by-paragraph audit

Walk the entire script paragraph by paragraph. For each paragraph, rate:

- **Keep** — has concrete detail, earns its place, advances the argument or ups the stakes.
- **Soft** — reads OK but doesn't have a hook. Cold viewer might drift here.
- **Cut** — can be removed without losing the through-line. Restating, over-explaining, or redundant with an adjacent paragraph.

Output: list of Soft and Cut paragraphs with line numbers.

### Step 5 — Payoff structure

Is the strongest single reveal or reframe in the **back third** of the script (for a 10-min video, roughly after minute 7)? Or is the best material front-loaded and the back half is just denouement?

If the strongest material is in the front half, flag this. The viewer has no reason to stay.

Options to suggest:
- Move the strongest reveal to the close
- Add a specific payoff to the end that earns the full watch
- Restructure so the argument escalates rather than tapers

### Step 6 — Ending test

Read the final paragraph. Does it:
- End abruptly when the point lands? ✓
- Re-orient the viewer's sense of the category? ✓
- Or wind down with a rhetorical coda, a "so remember…", or a moral? ✗

Per MrBeast: "The video endings must always be abrupt to protect retention." A 3-sentence rhetorical wrap-up is a drag on AVP.

---

## Phase B — Prose Quality

The original prose-review pass. Now scored as supplementary to retention.

### Factual grounding
Every number, proper noun, direct quote, and year must trace to `research.md`. Flag unverified specifics.

### Verbatim quotes
For each direct quote in the script, locate the corresponding quote in `research.md` and confirm word-for-word match. Flag any mismatch, even single-word insertions.

### Banned phrases
Ctrl-F the script for every phrase in `style_guide.md`'s "Hard bans" list. Report hits.

### Accessibility
For every technical term used in the script, check whether it's glossed on first appearance. Flag terms used without plain-English cover.

### One-idea-per-paragraph
Flag paragraphs that do two or more things. Suggest splits.

### Visual-text redundancy
Where a `[VISUAL: …]` cue shows content that the narration also enumerates (e.g., visual is a table of X/Y/Z, narration recites X/Y/Z), flag it. The visual and narration should complement, not duplicate.

---

## Output format

The judge returns, in order:

1. **Verdict**: one sentence — "ship", "ship with fixes", or "rework" (with the main reason).

2. **Phase A — Retention**
   - Expectation match: PASS / FAIL (with reason)
   - First-minute danger sentences: list with line numbers and fix suggestion
   - Re-engagement audit:
     - Minute-3 region: PASS / FAIL
     - Minute-6 region: PASS / FAIL
     - For each FAIL, suggest a re-engagement beat from the research
   - Soft/Cut paragraphs: list with line numbers and reason
   - Payoff structure: strong / weak (with reason)
   - Ending test: abrupt / winds-down (with specific line to cut if applicable)

3. **Phase B — Prose**
   - Factual grounding issues (list)
   - Verbatim quote mismatches (list)
   - Banned phrases (list or "none")
   - Accessibility gaps (list)
   - One-idea violations (list)
   - Visual-text redundancy (list)

4. **Top 5 line-level fix suggestions** — in priority order for the writer.

Be rigorous. A script can be prose-clean and still fail retention. Surface both.
