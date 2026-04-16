# Shorts Script Judge Rubric (v2 — two-phase, coherence-grounded)

The pre-publish quality gate for short-form video. Anchored in `shorts_bible.md`.

The judge does NOT pick a winner among the 3 angles — that decision belongs to the YouTube/Reels/TikTok algorithms 24 hours after posting. The judge's only job: **catch Bible-violating shorts before they get an A/B slot.** A broken short doesn't deserve audience time.

**The Bible already requires argument coherence.** Commandment 4 says the body serves the hook. Commandment 6 says the payoff is "satisfied but surprised." Neither is achievable if a body beat contradicts, dilutes, or requires unstated context the viewer doesn't have. So coherence isn't a separate axis — it is load-bearing for Bible compliance, and this rubric is structured to actually enforce it.

---

## The two-phase protocol

The judge runs as **two separate Agent invocations**, in sequence. This is non-negotiable: running them as one conflates the cold-viewer experience with rubric-driven pattern-matching, which is how the v1 rubric let Ep 006 Angle A pass at 9/10 despite an internal contradiction a naive reader caught on first read.

### Phase 0 — Naive cold read (script-only)

**Agent gets:** the angle's `script.md`. Nothing else. No Bible. No rubric. No packages.md. No research.

**Agent's job:** react as a first-time viewer. Answer these five questions in plain language:

1. What is this video claiming? One sentence.
2. Walk through each narration beat. After hearing each one, did your understanding of the claim get **sharper**, **fuzzier**, or **stay the same**? Why?
3. Did the ending resolve the claim the opening line made? Yes / no / partially.
4. Did any beat confuse you, make you stop to think, or feel like it was telling you something that didn't fit the claim? Quote the narration text.
5. If you had to explain this video's argument to a friend, could you? Write the one-line summary.

**Output:** a 300–400 word naive-read report. Honest reactions only — no rubric application.

### Phase A + B — Rubric grading

**Agent gets:** the Bible, this rubric, the script, the Phase 0 naive-read report (as evidence), the rendered first-frame image, the three cover images, the video duration, and the angle's `packages.md` entry.

**Agent's job:** score Phase A (binary gates) and Phase B (0–10 retention prediction) using the Phase 0 report as the source of truth for Gate 10 and for the hook-vs-body coherence call in Phase B.

---

## Inputs the Phase A+B judge receives

1. `shorts_bible.md` — full text
2. `shorts_script_judge_rubric.md` — this file
3. `shorts/<A|B|C>/script.md` — the script
4. **The Phase 0 naive-read report** — the load-bearing evidence for Gate 10 and for the hook-claim-strength Phase B scoring
5. `shorts/<A|B|C>/images/001.png` — first frame
6. `shorts/<A|B|C>/covers/{cover_reels,cover_shorts,cover_tiktok}.png`
7. Video duration in seconds (from `audio_timings.json` or ffprobe)
8. Angle's entry in `packages.md` (for declared hook concept, length strategy, loop technique)

The judge **must Read each PNG** into visual context. A prose description of an image is not the image.

---

## Phase A — Pre-publish gates (pass / fail)

These are binary. **Any single fail blocks publishing.** No partial credit.

### Gate 1: First-frame thumb-stop

Read `images/001.png`. Ask: *"would a viewer scrolling the feed with sound off pause for this in 1.7 seconds?"*

- ❌ FAIL if the first frame is: black, a logo bumper, a watermark, a "hey guys" face-shot, an empty plate, a generic stock illustration, or anything an LLM might caption "blurry / nondescript / unclear subject"
- ❌ FAIL if hook overlay text extends past the horizontal safe zone (`thumbnail_text.py` auto-shrinks; a fail here means the shrink still wasn't enough — text is too long)
- ✅ PASS if the first frame contains: a visually anomalous subject, peak emotional moment, contradictory composition, striking color, or a text overlay that completes a curiosity gap

### Gate 2: Hook ≤ 3 seconds, sound-off

Read the script's first paragraph. Read it as on-screen text only (sound-off simulation).

- ❌ FAIL if the hook requires audio to make sense
- ❌ FAIL if the hook line exceeds ~10 words or 50 characters (won't fit on-screen at burned-in caption size in 3 seconds at 160-180 WPM). A two-sentence hook is allowed only if both together ≤ 10 words.
- ❌ FAIL if the hook is a topic restatement ("today let's talk about X") rather than a curiosity-creating claim
- ✅ PASS if the hook contains a power word, a specific number, a contradiction, or a violating-expectation claim, AND is sound-off legible

### Gate 3: Length in valid band

Pull the final video duration from `video.mp4` or audio_timings.json.

- ❌ FAIL if duration is 25.0–40.0 seconds (the Bible's "death zone")
- ❌ FAIL if duration > 60.0 seconds in watch-max strategy
- ❌ FAIL if duration < 11.0 seconds
- ✅ PASS if 11.0–25.0s (loop-max) or 40.0–60.0s (watch-max)

The angle's `Length strategy:` field in `packages.md` must declare the intent before production. The judge confirms the actual duration matches.

### Gate 4: Trailing-second cut

Read the script's last paragraph and the audio_timings.json final segment.

- ❌ FAIL if the script ends with: "thanks for watching," "if you liked this," "follow for more," or any sign-off
- ❌ FAIL if the audio's final segment is silence > 0.5 seconds (Hoyos's 25%-retention-cliff finding)
- ❌ FAIL if the script's last line is summary/recap rather than payoff
- ✅ PASS if the last narration beat IS the payoff, and the audio cuts within ~0.3s of the last word

### Gate 5: Loop seam engineered

Read the angle's `Loop technique:` field in `packages.md`. Read the script's first and last paragraphs.

- ❌ FAIL if the script provides no mechanism for the viewer to want to rewatch
- ❌ FAIL if the visual cue for the last frame is unrelated to the first frame in match-cut strategy
- ❌ FAIL if `Loop technique:` is one of the five named techniques but the script doesn't actually implement it
- ✅ PASS if the loop technique is named AND visible in the script's structure

### Gate 6: Captions burned in

- ❌ FAIL if `video_nocaptions.mp4` does not exist (caption pass never ran — user likely passed `--no-captions`)
- ❌ FAIL if `video.mp4` and `video_nocaptions.mp4` are byte-identical
- ✅ PASS if `video_nocaptions.mp4` exists AND `video.mp4` differs from it (size delta ≥ ~1KB)

### Gate 7: No foreign watermarks

- ❌ FAIL if any platform logo (TikTok, CapCut, Instagram) is visible in any frame
- ✅ PASS if clean. Your own brand/logo is fine.

### Gate 8: Safe-zone compliance

Read `images/001.png`. Mentally overlay the safe-zone box: top 250px clear, bottom 400px clear, right 120px clear.

- ❌ FAIL if hook text or critical visual subject overlaps the bottom 400px or right 120px
- ❌ FAIL if any overlay text is cropped at the horizontal edges (indicates `thumbnail_text.py`'s auto-shrink couldn't fit the text, or the shrink output is below readable threshold)
- ✅ PASS if all critical content is inside the safe zone AND all text renders fully within frame

### Gate 9: Covers rendered for all three profile surfaces

For each of `cover_reels.png` (1080×1440), `cover_shorts.png` (1080×1920), `cover_tiktok.png` (1080×1920):

- ❌ FAIL if missing
- ❌ FAIL if no text overlay
- ❌ FAIL if cover IS the first frame (different jobs — covers must be their own asset)
- ❌ FAIL if any real typography on the cover is from the AI base image (garbled pseudo-letters); all readable text must come from the PIL overlay pass
- ❌ FAIL if text would not be legible at 120px sampled view
- ✅ PASS otherwise

### Gate 10 — Cold-viewer argument coherence (from the Phase 0 report)

**Read the Phase 0 naive-read report first.** Do not simulate a cold viewer yourself — use the actual cold-viewer data from Phase 0.

- ❌ FAIL if the Phase 0 report says the claim got **fuzzier** on any body beat
- ❌ FAIL if the Phase 0 report says the ending only **partially** resolved the opening, or did not resolve it
- ❌ FAIL if the Phase 0 reader independently quoted a beat as confusing, contradictory, or requiring unstated context
- ❌ FAIL if the Phase 0 reader's one-line "explain to a friend" summary adds qualifications the hook did not ("though the picture's messier…", "it depends…", "kind of…") — those hedges are evidence the body did not serve the hook
- ✅ PASS if every beat in the report was marked sharper or stayed-the-same, the ending resolved the opening cleanly, and the friend-summary reads as a direct restatement of the hook's claim

---

## Phase B — Retention simulation (0–10 scored)

Phase A passed. Now predict whether real viewers will retain.

### Scroll-stop visual power of first frame (0–3)

- +1 emotional anchor (face with high-arc emotion OR a visceral non-face anchor)
- +1 the first frame contains an opening text overlay (≤5 words, ≤20 chars, high-contrast fill+stroke, legible at 120px)
- +1 curiosity trigger: a scrolling stranger would pause specifically because this image is contradictory or violating-expectation — not just "competent"

### Hook claim strength + body-vs-hook coherence (0–3)

- +1 sound-off legibility of the hook
- +1 power word OR concrete specificity in the hook
- +1 **every body beat strengthens or specifies the hook** — no beat introduces facts that undermine the hook's premise or pull the viewer's attention to something the hook didn't promise. Source this point from the Phase 0 report: if any beat was marked "fuzzier," this point does not score.

### "But/Therefore" storytelling + 5th-grade readability (0–2)

- +1 every paragraph except the first uses real **but / therefore** causation — the word signals an actual argumentative turn, not a rhythmic transition
- +1 5th-grade or lower readability; any named term introduced must have its mechanism or referent legible from within the script (not require outside knowledge per the Phase 0 report)

### Payoff resolves the hook + loop engineered (0–2)

- +1 **the last beat resolves the specific claim the hook made.** A payoff that's punchy but tangential does NOT score this point. Source from Phase 0: if the reader said the ending only partially resolved the opening, this point does not score.
- +1 the loop technique is engineered into the structure (last frame ≈ first frame, OR ending recontextualizes opening, OR open-question close, OR cliffhanger reversal)

---

## Score gate

- **All Phase A gates PASS AND Phase B ≥ 7/10 → publish.**
- **Any one Phase A fail OR Phase B 5–6/10 → re-cut once.** Target the lowest-scored sub-item OR the failing Phase A gate. Re-run the two-phase judge on the recut.
- **Multiple Phase A fails OR Phase B < 5/10 → escalate to user.** Show the scorecard + the Phase 0 naive-read report and ask: re-cut, kill this angle, or override and post anyway?

---

## When to run the judge

**Run the two-phase judge at Stage 5a+ (post-script, pre-audio)** — before ElevenLabs TTS and before any image generation. A Gate 10 fail at this point costs nothing to fix (just rewrite the script). A Gate 10 fail caught at Stage 6 (post-assembly) costs a full audio + image + ZapCap re-roll.

**Re-run the visual-only gates at Stage 6 (post-assembly)** — Gates 1, 6, 7, 8, 9 must be re-checked on the actually-rendered output. Phase 0 and Gate 10 don't need to re-run; their verdict from Stage 5a+ carries forward as long as the script didn't change.

---

## What this judge does NOT do

- It does not predict views. The algorithm is the ground truth.
- It does not pick 1 of 3 angles. That's `analyze_shorts.py`'s job at the 24h mark.
- It does not score the long-form script. Use `script_judge_rubric.md` for long-form.

**It does grade coherence.** The v1 rubric's exclusion — *"It does not grade thesis quality or factual specificity"* — was the bug that let incoherent scripts through. Coherence is load-bearing for the commandments the rubric already enforces.
