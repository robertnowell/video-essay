# Package gate judge rubric (v2 — feed simulation)

## Guiding principle

The channel's goal is **intriguing content that is plausible, falsifiable, and honestly sourced from accessible secondary materials**. Intrigue is the motivation; honesty is the floor. The channel is a secondary-source curator — it does not do primary research, and packages whose theses would require fabricating or misrepresenting primary sources must be rejected at the gate.

**The click decision is visual, not prose.** A scrolling YouTube viewer sees only a thumbnail and a title. They do not see the thesis, the research leads, or any supporting prose. The judge must therefore separate two jobs:

1. **Is this episode honestly buildable and on-promise?** — uses thesis + research context. Binary gate, pass/fail.
2. **Would a scrolling stranger click this?** — uses only the rendered thumbnail + working title, nothing else. 10-point scored evaluation.

This rubric enforces that separation.

## How the gate works

Used by an LLM-as-judge Agent invocation at stage 2 (package gate) and stage 3 (title/thumbnail lock). The judge receives:

- This rubric
- `style_guide.md`
- `packages.md` (with thesis, working title, thumbnail brief per package)
- The rendered thumbnail images for each package (the judge must Read each image into visual context)

The judge runs **in two explicit phases in one call**:

- **Phase A — Binary gates**: read thesis prose, check each package against the 3 gates below.
- **Phase B — Scored scoring**: for surviving packages, **ignore the thesis prose entirely**. Score from rendered thumbnail + working title only. Explicitly simulate a YouTube viewer scrolling the feed with no prior knowledge of the channel or episode.

The human only steps in when they explicitly override at the gate with a phrase like "I'll pick" — in which case the Agent is not invoked and the rendered thumbnails are shown to the human for visual comparison.

---

## Phase A — Binary gates (pass/fail, run before scoring)

A package must pass **all three** gates to proceed. Failing a gate eliminates the package before scoring.

### Gate 1 — Feasibility

> **Can this thesis be plausibly supported by accessible tier-1 / tier-2 secondary sources — peer-reviewed papers, established books, museum conservation studies, Wikipedia, journalistic archives — without fabricating primary research, and while being honestly up-front about any contested or interpretive parts?**

A package passes if the answer is yes, *even marginally* — "yes, as one live hypothesis in the literature that can be honestly presented as such" is a pass. Fails if the central claim depends on inventing sources, requires primary-source access the channel doesn't have, or presents contested interpretations as settled fact without flagging the contest.

### Gate 2 — Banned phrases

The working title and thumbnail brief must not contain any phrase from the `style_guide.md` "Hard bans" list (e.g., "dive in", "unpack", "you won't believe", "fascinating", "in this video"). Pass/fail on title + brief only. The script will be checked separately at Stage 4.

### Gate 3 — Package coherence

The thesis as written must genuinely support what the title + thumbnail promise. If the title implies a scandal and the thesis only discusses structural math, they are fighting each other — fail. If the thumbnail shows a dramatic reveal and the thesis is a how-it-works explainer, they are not aligned — fail.

**Failed packages are eliminated before scoring.** If all three packages fail, return `Winner: none` with explanation so the user can redraft.

---

## Phase B — Scored criteria (10 points total; simulate the feed)

**Critical instruction to the judge**: at this phase, ignore the thesis prose. You have only two pieces of input per surviving package: (a) the rendered thumbnail image, (b) the working title string. Score from a cold-viewer perspective — a YouTube user scrolling their feed who has never heard of the channel or the topic.

### Criterion 1 — Scroll-stop visual power (0–5)

The dominant criterion. Judged from the rendered thumbnail alone. Award points additively, cap at 5:

- **+1 Emotional anchor**: a face with high-arc emotion (shock, awe, confusion, disgust) OR a visceral non-face anchor (a contradiction visible in one second — e.g., one bandaged and one healthy leg both stamped "DENIED"; a striking object with dramatic lighting; a glitch or anomaly).
- **+1 Heavy text overlay**: ≤5 words, ≤20 total chars, heavy sans-serif (Impact/Bebas-style), ≥75pt-equivalent at 1280×720, high-contrast fill with stroke. Pure-visual thumbnails score 0 here unless the channel has years of subscriber gravity (a new channel cannot counter-program on minimalism).
- **+1 Composition micro-checks**: subject is off-center (rule-of-thirds), legible when mentally scaled to 120px wide (mobile feed test), bottom-right ~180×50 region clear for YouTube's duration-stamp overlay.
- **+1 Visual self-containment**: the image alone communicates the hook in 1.5 seconds. You do not need the title to understand *something weird or tension-filled is happening here*. If the title is the only thing carrying the click promise, the thumbnail gets 0 here.
- **+1 Curiosity trigger**: a scrolling stranger would pause specifically because this image is contradictory, violating-expectation, or weirdly specific — not just because the craft is competent. "Competent but expected" = 0.

**Hard-fail the entire criterion with 0** if the thumbnail reads as "art-gallery aesthetic" — austere, minimal, subtle, pastel, or missing a curiosity trigger. Practitioner CTR data (Paddy Galloway, MrBeast leaked doc, VidIQ A/B studies, Banana Thumbnail failure taxonomy) is unambiguous that this aesthetic craters clickthrough for channels without subscriber gravity.

### Criterion 2 — Title clarity (0–3)

Judged from the working title alone, read as a mobile YouTube feed entry.

- **+1** The title makes a concrete claim, names a number, or opens a specific curiosity gap — not a topic restatement. ("Your Cat's Healthy Leg Is Pre-Existing Too" names a specific contradiction; "Pet Insurance Explained" is a topic restatement → 0.)
- **+1** ≤10 words, reads cleanly at mobile size. Titles over 12 words get truncated and score 0.
- **+1** Title + thumbnail combine to a complete click promise without redundancy. Each does work the other doesn't — the title says what the thumbnail can't show, the thumbnail shows what the title can't say. If the title just describes the thumbnail, or vice versa, score 0.

### Criterion 3 — Intrigue-from-outside (0–2)

Given ONLY the title + thumbnail, how counterintuitive is the implied promise?

- **+1** Promises a counterintuitive or contradictory idea that's visible from the surface ("the healthy knee is also pre-existing" — wait what?).
- **+1** Memorable: someone who saw this in their feed could describe it to a friend from memory later. Weird specifics beat generic category promises here.

---

## Tiebreaker order

When two or more packages tie on total score:

1. **Scroll-stop Visual Power** — higher wins. Always.
2. **Title Clarity** — higher wins.
3. **Intrigue-from-outside** — higher wins.

Thesis specificity is **never** a tiebreaker. It is a gate, not a score. A richer thesis does not make a weaker thumbnail clickable.

---

## What the judge does NOT evaluate

- **Scroll-stop competitive performance** against a live feed. The judge simulates the decision as a cold viewer; it cannot predict actual CTR against a specific competitive set.
- **Voice fit**. The judge has no calibrated prior on the creator's personal voice.
- **Novelty** ("has anyone else made this video"). Models hallucinate confident answers on this question.

If any of these matters for a given episode, the user overrides with "I'll pick" and selects manually.

---

## Output format

The judge returns, in order, and *only* these:

1. **Phase A — Gate results.** One line per package: `Package A: PASS` or `Package A: FAIL — <gate name> — <one-sentence reason>`. If any package fails, do not score it in Phase B.

2. **Phase B — Scorecard table.** One row per passing package, columns: Scroll-stop (0–5), Title Clarity (0–3), Intrigue-from-outside (0–2), Total (/10). Each cell contains the score and a one-sentence rationale. The rationale must reference only what's visible in the thumbnail image or the title string — never the thesis.

3. **Flags.** Bullet list of execution issues on the thumbnails themselves (rendered poorly, text illegible at small size, etc.). Empty bullet list is fine.

4. **Weakness analysis.** For each passing package, 1–2 sentences identifying the lowest-scoring sub-item (e.g., "no emotional anchor" or "title is a topic restatement"). Feeds the next round's fix instructions in the eval-optimize loop.

5. **Winner pick.** One heading: `## Winner: Package <N>`. Followed by a 2–3 sentence rationale grounded strictly in visual power + title clarity. No appeals to thesis quality, research depth, or voice.

**Hard constraint**: exactly one Winner heading. Pick once.

---

## Multi-round evaluation

When the judge receives thumbnails from multiple rounds (Rounds 1+2, or Rounds 1+2+3):

1. Score ALL thumbnails on the same criteria using the same scale. No bonus for being new.
2. Present a single unified scorecard table using round-prefixed labels (R1-A, R1-B, R2-A…).
3. Pick ONE winner across all rounds based on total /10.

---

## What changed from v1

- Total weight: 15 → 10 points. Visual power is now 50% of the score (was 20%).
- "Style-guide compliance" and "Thesis specificity" moved from scored criteria (6 points combined) to binary gates (pass/fail).
- "Hook legibility" (thesis reconstruction from prose) removed as a criterion. Replaced with the visual-self-containment sub-item inside Scroll-stop visual power.
- "Intrigue" now requires the judge to ignore the thesis and score only the title + thumbnail's surface promise.
- Tiebreaker no longer ranks thesis specificity — visual power always wins ties.
- Two-phase invocation is mandatory: gates first (with thesis), then scoring (without thesis).
