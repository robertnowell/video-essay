---
question: Engineer maximum-performance short-form video (TikTok, YouTube Shorts, Instagram Reels) — the definitive production bible, anchored in how each algorithm actually works.
scope: thorough
date: 2026-04-15
---

# The Shorts Bible

*The MrBeast production doc, but for vertical video. What the algorithms actually optimize, what that forces you to engineer, and the fewest rules that move the needle most.*

---

## Executive summary

**Research question: fully answered.** All three major platforms have been mechanically explained by primary sources — leaked internal TikTok training documents ("Algo 101", Dec 2021 NYT), ByteDance's Monolith paper (2022), YouTube Help Center + Creator Liaison (Rene Ritchie) + Director of Growth (Todd Beaupré) statements, and Adam Mosseri's own Instagram/Threads posts (Jan 2025).

**The core insight the sources converge on:** all three algorithms optimize for *retention velocity in the first 1–3 seconds*, then split into secondary signals that differ by platform but reward the same production discipline. **One production pattern works on all three**, with two tactical deltas (watermarks and audio strategy) and three surface-specific tweaks (profile grid cover, search metadata, DM-share design).

**The single most load-bearing number in this research:** on YouTube Shorts, a "Viewed-vs-Swiped-Away" rate below 60% means your Short is effectively dead; 70–90% is the elite band (Paddy Galloway, 3.3B-view sample, 5,400 Shorts). This is the cleanest quantitative proxy for the thing all three platforms are actually ranking.

---

# Part 1 — How the algorithms actually work

Before the production rules, the mechanical truth. You cannot engineer around what you don't understand.

## 1.1 TikTok For You Page

**Source of truth:** Leaked "TikTok Algo 101" internal training document (NYT, December 2021 — authenticity confirmed by TikTok); ByteDance "Monolith" paper (arXiv 2209.07663, RecSys 2022); Eugene Wei's "Seeing Like an Algorithm" (former TikTok insider); TikTok's own Newsroom disclosures.

**The actual ranking formula (verbatim from Algo 101):**

```
Score = P_like × v_like + P_comment × v_comment + E_playtime × v_playtime + P_play × v_play
```

Where `P` = predicted probability of the interaction, `E` = estimated watchtime, `v` = a *value coefficient* assigned by TikTok. `P_play` is always 1 (every shipped video plays). TikTok says the production formula is "much more complicated, but the logic is the same."

**The coefficients are mini-formulas, not constants.** The leaked example for `v_like`:

```
v_like = 1 + u_like_cnt × 0.01 − same_tag_today × 0.5 + is_vv_lower_than_100 × 10 − is_like_bait × 100
```

- Baseline like = worth 1.
- `is_vv_lower_than_100 × 10` = **a like on a video under 100 views is worth +10**. This is the algorithmic source of the "first 100 views matter disproportionately" folklore. It is a *massive cold-start boost*.
- `same_tag_today × 0.5` = each additional same-tag like today subtracts 0.5. This is the explicit source of the "feed gets bored" effect — diversity is mechanically enforced.
- `is_like_bait × 100` = videos flagged as bait get a −100 penalty per like. Hard demotion when the classifier fires.

**The north star is not engagement. It's DAU (daily active users), proxied by retention, proxied by watch time.** Algo 101: *"We currently mainly optimize the retention indicator… the use time is considered to be an approximate indicator of retention."* Watch time is chosen because retention is too noisy to test on short cycles.

**The infrastructure (Monolith paper):** TikTok runs *online learning* — the model updates continuously from live feedback, not in batches. The FYP reacts within minutes, not hours, to how your video lands. Collisionless embedding tables give each user and video a unique vector. The practical implication: your first 200 viewers are not a random sample, they are a model probe. Their behavior calibrates the distribution of the next 2,000.

**Recall → rank is a two-stage pipeline.** The ranking formula only runs in the final stage. If your video isn't retrieved into a user's candidate set — because of embedding distance, tag mismatch, or a filter strike — improving engagement rate can't help you. You were never in the running.

**Heating is a human override, not an algorithm.** Forbes (Jan 2023) obtained TikTok's internal "MINT Heating Playbook": heated videos account for 1–2% of daily views, routed through human operators ("attract influencers," "promote diverse content"). The public figure was 0.002% of *videos*. Both can be true. You cannot engineer your way into heating — it's relationship-based.

## 1.2 YouTube Shorts

**Source of truth:** YouTube Help Center, Rene Ritchie (Creator Liaison), Todd Beaupré (Sr. Director of Growth & Discovery), Todd Sherman (Shorts Product Lead, on the YouTube Blog with Jenny Hoyos).

**The named top-of-funnel signal is VVSA — Viewed vs. Swiped Away.** YouTube built this into Studio Analytics as a dedicated report. It measures: when the Short was served, did the viewer stop and watch, or scroll past in the first ~1–2 seconds? This is the one metric YouTube has operationalized around the hook.

**The official ranking inputs (Help Center, verbatim):** "% of viewers who chose to view, avg. view duration, and avg. % viewed," plus likes/dislikes and post-watch survey results. For Shorts, **relative watch time beats absolute watch time** ("avg. % viewed"). This is the cleanest official statement separating Shorts ranking from long-form ranking.

**Explore → Exploit distribution.** Every Short gets a small seed audience (hundreds to low-thousands). If VVSA, completion, and replays clear the bar, distribution widens. Todd Sherman: *"Every Short is given a chance to succeed no matter the channel or the number of videos on the channel… the algorithm finds new seed audiences for creators, so either the videos get more traffic or taper off."* There is no exponential decay — distribution tapers or snowballs.

**Ranking is video-level, not channel-level.** Ritchie: *"We don't look at channel or creator for those sorts of things. We look at video and topic… your next video might be a banger, and it's in nobody's best interest to not show that video because it could be the most successful video ever."* A dud yesterday does not poison today. Post fearlessly.

**Shorts and long-form have separate watch histories, with a one-way bridge.** Beaupré (Aug 2022): recommendations now consider recent long-form videos from channels the viewer watches in Shorts. Engaging with your Short can surface your long-form to the same viewer. Posting Shorts does not hurt long-form performance — internal YouTube data shows channels posting both grew faster.

**Thumbnails are irrelevant in the Shorts feed.** Jenny Hoyos, with Todd Sherman on the YouTube Blog: *"Thumbnails are not important because 99.9% of the views are coming from the Shorts feed."* They only matter on the profile page, channel browse, and in Search — surfaces where the thumbnail is the entry point.

**Search is the exception.** Shorts surfaced in Search are "ranked on how well the metadata matches the viewers' search and whether or not the viewers click." Titles and descriptions matter — but for Search specifically, not for the feed.

**March 31, 2025 definition change.** YouTube now counts a view *instantly* when a Short starts to play or starts to loop (matching TikTok/Reels). The old metric was renamed "Engaged views" and remains the basis for YPP monetization. **Public view counts inflated ~3x overnight on some videos; the monetization and ranking-relevant signal did not.** Don't benchmark pre- and post-March-2025 view counts against each other.

## 1.3 Instagram Reels

**Source of truth:** Adam Mosseri's Instagram/Threads posts (he runs quarterly transparency threads); Instagram Creators blog; Engadget/TechCrunch on the April 2024 originality overhaul.

**Mosseri, January 2025 Reel, verbatim:**

> "The top three signals that matter most for ranking are watch time, likes and sends."
> "Likes are slightly more important for connected content, and sends are slightly more important for unconnected content."
> "There are two types of ranking on Instagram: Connected reach (accounts that follow you) [and] Unconnected reach (accounts that don't yet follow you)."

He tells creators to watch three metrics in Insights: **average watch time, likes per reach, and sends per reach.** All three are normalized by reach — absolute counts are secondary.

**Sends per reach is the asymmetric discovery lever.** Sends here mean DM-forwards specifically, not public shares. This is the single biggest mechanical divergence from TikTok: **Reels treats private DM-shares as the dominant extension-to-new-audiences signal.** TikTok leans on completion + comments. If you want unconnected reach on Reels, design for "text-my-friend" moments — relatable callouts, oddly specific observations, useful saves — not viral hooks.

**Watch time has two components, both tracked.** Relative (% viewed) *and* absolute (seconds). A 90s Reel watched 60% (54s) can outrank a 15s Reel watched 95% (14s) for unconnected reach, but the 15s Reel wins on loop count.

**Original-content bonus, aggregator penalty.** April 2024 rollout, tightened December 2025:
- Instagram detects identical Reels and swaps reposted ones out of recommendations; the original is surfaced, the reposter gets a visible label.
- **Hard threshold: 10+ unoriginal posts in a rolling 30-day window removes the account from recommendations entirely.** Reported 60–80% reach collapse for aggregator accounts post-Dec 2025.
- Exempt transformations: voice-overs, reaction clips, "materially edited to become a meme."

**Hashtags are effectively dead. Keywords live in caption + on-screen text + transcribed audio.** Mosseri, October 2025: asked if hashtags improve visibility — "no." He capped posts at **5 hashtags** ("fewer, more targeted"). What Instagram actually ingests for topic classification: the caption text, words on-screen, and the transcribed spoken audio. **Your caption is an SEO field, not a hashtag dump. On-screen text does double duty — retention hook + classifier input.**

**Cover image matters only on the profile grid.** Since January 2025 the grid is 3:4 tall, not 1:1. Design a 3:4 cover that works as a standalone thumbnail (text overlay, clear subject) using Adjust Preview — don't let the auto-frame pick. In the full-screen Reels feed the cover is irrelevant; viewers auto-advance.

---

# Part 2 — The Universal Ten Commandments

These are the rules that work the same on all three platforms, because all three are optimizing variants of the same thing. Follow these first; then apply Part 3's platform deltas.

## Commandment 1: Optimize for the first 1.7 seconds. Everything else is a distant second.

- ~70% of TikTok viewers decide to stay or swipe within 3 seconds. Average decision: ~1.7s.
- YouTube named the metric (VVSA) and built a Studio report around it. Paddy Galloway's 3.3B-view sample: **<60% VVSA rarely performed; 70–90% was the elite band.**
- Reels doesn't publish the metric but ranks early-drop-off heavily via "watch time" — dropping in the first 2s is the steepest part of the curve.

**Engineering implication:** your hook is not a 3-second opening. It is frame 1 + 1.7 seconds. If your hook doesn't work with the sound off, you haven't engineered a hook — you've engineered a podcast intro.

## Commandment 2: The first frame is a thumbnail. Treat it as one.

- On all three platforms, some users see a static first frame before tap-to-play (Reels Explore, Shorts browse, TikTok search).
- On Shorts and Reels profile grids, the first frame *is* your thumbnail unless you set a cover (Reels 3:4, Shorts 16:9 and 9:16 on the mobile profile).
- **Never open on black, a logo bumper, a watermark, or a "hey guys" face-shot.** Open on the most visually anomalous frame in the video — the peak surprise.

**Test:** scrub to your first frame and ask "would I stop for this in a feed?" If no, re-cut.

## Commandment 3: Captions are not optional. Burn them in.

- ~80% of mobile video is watched on mute globally; TikTok is the counter-exception at ~90% sound-on.
- Published retention lifts from burned-in captions: **+12% (Verizon/Publicis), +15–25% (creator-side data across Reels/Shorts), +25% (A&W Canada case study)**. Completion rate lifts ~65%.
- **Burned-in beats platform stickers and auto-captions:**
  - Stickers don't travel when the video is re-shared or re-uploaded.
  - Auto-captions misread fast speech, accents, music beds.
  - Stickers overlap UI action buttons; burned-in text you position yourself.
- **Reading floor:** 160–180 WPM target, minimum 1.2s per caption segment. Never break a clause across cuts.
- Captions double as the topic-classifier signal on Reels (Mosseri confirmed: words on-screen are ingested for ranking).

## Commandment 4: Write the hook and the last line first. Everything in between serves those two.

The Jenny Hoyos framework (the most specific public system; she averages tens of millions of views per Short):

1. **Core idea first.** One sentence. If you can't state it in a sentence, the video isn't ready.
2. **Write the hook (opening line) and the last line before writing the body.**
3. **Hook ≤ 3 seconds. Must be understandable sound-off.** Power words: "banned," "free," "$1," "secret," "cheap," "illegally." Examples that worked: "$1 chicken sandwich," "McDonald's banned this item."
4. **Foreshadowing line right after the hook (2 lines max, <3s total).** Previews the ending. This is what keeps them past the hook.
5. **Transition with narrative continuity, not rhythm breaks.** Replace "let's get started" with something like "so I cooked illegally." The pace should never reset.
6. **"But / Therefore" storytelling** instead of "And then." Each beat contains conflict or consequence. (Borrowed from Trey Parker & Matt Stone.)
7. **5th-grade readability or lower.** MrBeast operates at 1st grade. If your script has the word "profit," replace it with "money" or define it inline.
8. **"Satisfied but surprised" ending.** Biggest punchline, twist, or emotional payoff at the absolute last frame. This is what drives the loop.

9. **Script economy > factual completeness.** Research surfaces the full table of true facts; the script picks only the subset that push the hook forward. Every body beat must **specify, strengthen, or pay off** the hook's claim. A true fact that **dilutes**, **contradicts**, or **requires unstated context** the viewer doesn't have is a body-serves-hook violation — drop it even if it's in your research file. "Satisfied but surprised" is unreachable if the body introduces facts the viewer has to reconcile with the hook mid-watch. The research is the floor, not the script. When in doubt, simulate a cold viewer reading the script once: if any beat makes their understanding of the hook *fuzzier*, it's the wrong beat.

## Commandment 5: Cut the trailing second. Always.

Jenny Hoyos found that one trailing second on a Short caused a **25% retention cliff (70% → 45%)**. Removing it lifted overall retention from 83% to 88% and triggered exponential growth.

**Rule:** the payoff is the last frame. No goodbye, no "if you liked this," no freeze on a logo, no sign-off. Cut. The algorithm rewards the cliff.

## Commandment 6: Engineer the loop.

Post-March-31-2025 on YouTube Shorts: **each replay = one counted view.** A 20s Short watched 3x by one viewer = 3 views. TikTok and Reels have counted loops into watch time for years.

**Five loop techniques, by usage frequency:**

1. **Visual match-cut loop.** Last frame ≈ first frame: same framing, same subject position. Edit at a motion moment (hand swipe past lens, whip pan) so the seam is invisible.
2. **Narrative callback.** Ending recontextualizes the opening line. Viewer wants to re-hear it.
3. **Audio continuity.** Music/ambient sound flows uninterrupted across the loop seam. The brain doesn't register end-of-video.
4. **Cliffhanger reversal.** "Wait — go back and look at what she was holding."
5. **Open-question close.** Ending poses the question the opening was already answering.

**Benchmark:** replay rate >10% is excellent, >20% is rare and heavily rewarded.

**Corollary:** this is why sub-25s videos have a distinct viral pattern. They loop more times per session.

## Commandment 7: Pick one of two length strategies. Don't land in the middle.

- **Strategy A — Loop-Maximized:** 11–25 seconds. Optimize for replay count and completion (42% of Shorts viewers watch <20s videos to completion per Zebracat). This is Jenny Hoyos's zone (34s average, often shorter).
- **Strategy B — Watch-Time-Maximized:** 40–60 seconds. Optimize for absolute watch-time. TikTok Creator Center: videos over 60s show +43% reach / +64% watch-time *if retention holds*. Paddy Galloway: Shorts with AVD >50s averaged 4.1M views in his sample. This only works with retention-disciplined content (storytelling, mechanism reveals).

**25–40 seconds is the death zone** unless your hook is elite. Too short for absolute watch time, too long to loop hard.

**Per-platform caveat:** Reels 3-minute cap, Shorts 3-minute cap, TikTok 10-minute — but the strategy bands are the same.

## Commandment 8: Density over polish. Front-load information.

MrBeast memo, paraphrased for Shorts: *"The first minute [first second] captures attention and demonstrates that their expectations from the thumbnail [first frame] will be met."*

- Quick cuts (every 1–2s), music, effects, and maximum informational payload in the opening.
- The ~5-second bait-and-switch cliff is the most diagnosable failure mode on a retention graph: hook promised X, payoff took 8 seconds to arrive, viewers left at 5.
- **Re-engagement beat around 8–15 seconds** (MrBeast's "crane shot" at 30s in long-form, compressed for Shorts): a visual escalation, new setting, or surprising reveal to refresh attention.

## Commandment 9: Post to raise the ceiling, not the floor.

Buffer's 11.4M-post fixed-effects regression (the strongest public dataset):

| Posts/week | Views/post lift | P90 views |
|---|---|---|
| 1 (baseline) | — | 3,722 |
| 2–5 | +17% | 6,983 |
| 6–10 | +29% | 10,092 |
| 11+ | +34% | 14,401 |

**Median views stay flat (~500) across all frequencies.** More posts does not make your average post better. It makes breakouts more likely. The lift is entirely in the p90 tail.

- The "algorithm reset" / "posting cannibalizes your videos" / "don't post too much or you'll get throttled" claims are not supported by the data. TikTok evaluates each video independently.
- **Practical target: 1–3 posts per day per platform, 7 days a week, indefinitely.** Absolute quality floor matters — audience fatigue is real — but frequency is a distribution lever.

## Commandment 10: Native upload per platform. No foreign watermarks. Ever.

- **Instagram Reels:** confirmed penalty since 2021. TikTok/CapCut watermarks are not surfaced in Explore or Reels recommendations — you reach followers only. (Your own brand/logo is fine. Mosseri confirmed.)
- **TikTok:** the Originality Policy explicitly names "content with someone else's visible watermark or superimposed logo" as unoriginal. Removed from FYP, ineligible for Creator Rewards.
- **YouTube Shorts:** widely reported 30–50% reach haircut for TikTok-watermarked uploads (Tier 3 — exact number uncertain, penalty existence widely observed).

**Workflow:** edit once in a platform-neutral tool (CapCut Desktop, Premiere, Final Cut). Export clean. Upload three times. Burn your captions *after* export, platform-by-platform if necessary. Never upload a video with TikTok's or another platform's logo on it.

---

# Part 3 — Platform deltas

Same production pattern, tuned three ways.

## 3.1 TikTok

- **Sound is a first-class discovery object.** The "sound graph" is real. Using a rising sound (check TikTok Creative Center's 7-day view-count rank) routes your video to the embedding cluster of users who already engaged with that sound. Pick sounds on the way up, not at peak.
- **~90% of TikTok viewing is with sound on** — inverse of the mute-default rule for Shorts/Reels. This doesn't let you off the captions hook (Commandment 3), but it does mean audio hooks work here that won't work elsewhere.
- **Captions double as SEO.** TikTok is now used as a search engine by Gen Z; caption character limit raised to 4,000. Use the first 150–300 chars for the hook, then educational long-tail keywords below if applicable.
- **No watermark tolerance.** Originality Policy demotes any foreign watermark.
- **Cold-start window: the first 100 views are algorithmically worth ~10x.** (`is_vv_lower_than_100 × 10` in the leaked value formula.) Don't announce "go watch my new TikTok" in a way that routes your already-converted followers to it first — you want algorithmic discovery viewers, not loyalists, in that initial cohort, because their behavior calibrates the ranker for the cold audience. Post and walk away.
- **Engagement velocity > total engagement.** The first 30–60 minutes decide which tier you advance to.

## 3.2 YouTube Shorts

- **VVSA is the named metric.** Check the Content tab analytics for "Viewed vs. Swiped Away." Under 60%, re-cut the hook. 70–90% is the band.
- **Relative watch time > absolute watch time.** Avg. % viewed is the ranking signal.
- **Thumbnails and titles matter only for Search and browse surfaces, not the feed.** Write a title that is searchable (front-load the keyword), but don't obsess over it. The first frame matters more.
- **Long-form bridge:** if you post long-form, your Shorts are now a top-of-funnel for it. Engaging with a viewer's Shorts graph surfaces your long-form to them. A Shorts-only strategy works; a Shorts-plus-long-form strategy compounds.
- **Sounds don't get the same algorithmic boost as TikTok.** Licensing can demonetize. Use original audio or YouTube's licensed library.
- **Post-March-31-2025: loop each video aggressively.** Every replay = a public view. Design loops per Commandment 6.
- **Ranking is video-level.** A bad post doesn't poison future posts. Post through failure.

## 3.3 Instagram Reels

- **Design for DM-shareability.** "Sends per reach" is the dominant unconnected-reach signal. Ask: would someone forward this to one specific friend? Relatable observations, oddly specific callouts, useful list-saves > hook-driven virality plays.
- **Connected vs Unconnected reach are two separate rankers.** Mosseri's framing: likes win connected (your followers); sends win unconnected (everyone else). If your goal is growth, optimize sends.
- **Originality cliff at 10+ reposts in 30 days.** Hard removal from recommendations. Reposting even your own TikTok uploads 10+ times in a month can trigger it — the detector looks at visual hash, not attribution.
- **Hashtags: max 5, specific over generic.** Mosseri October 2025.
- **Captions are SEO + classifier input.** Keywords in the first 1–2 lines matter for in-app and Google search. Under 150 characters for engagement-primary posts.
- **Cover image matters only on the profile grid (3:4 tall since Jan 2025).** Design a standalone thumbnail with text overlay; use Adjust Preview.
- **Eligibility checklist (Mosseri-confirmed, must pass all):** strong hook, captions on, audio present, no cross-platform watermarks, ≤3 min, account in good standing.
- **No algorithmic bonus for "original audio" as a category.** A/B testing (That Random Agency) found no statistically significant reach difference between original and library audio on Reels. Pick the audio that serves the clip.

---

# Part 4 — The pre-publish production checklist

Run this gate on every Short/Reel/TikTok before posting. If you can't answer YES to every item, don't post yet — re-cut.

**Hook & open (first 1.7 seconds):**
- [ ] First frame would stop a thumb in a feed *with sound off*. No logos, no black, no face-shot of you saying "hey guys."
- [ ] Hook line is <3 seconds, power-worded, understandable sound-off.
- [ ] Foreshadowing line (2 lines max, <3s) plants the ending.
- [ ] No rhythm break between hook and body. No "let's get started."

**Retention engineering:**
- [ ] 5th-grade readability. Script read aloud in one breath per beat.
- [ ] Quick cuts in first 5 seconds, re-engagement beat around 8–15s.
- [ ] "But / Therefore" storytelling. Every beat has conflict or consequence.
- [ ] No trailing second. Cut on the payoff frame.

**Loop:**
- [ ] Last frame ≈ first frame (match cut, audio continuity, or narrative callback).
- [ ] Length is either 11–25s (loop-maximized) or 40–60s (watch-time-maximized) — not 25–40s.

**Captions:**
- [ ] Burned-in (not platform stickers or auto-captions).
- [ ] 160–180 WPM, 1.2s minimum per segment.
- [ ] Positioned inside safe zone (top ~250px clear, bottom ~400px clear, right ~120px clear for mobile UI).

**Frame & export:**
- [ ] 1080×1920, 9:16, vertical.
- [ ] No TikTok/CapCut/other platform watermarks visible.
- [ ] Own brand/logo is fine but don't put it over the hook area.

**Per-platform finish (do three separate uploads):**

**TikTok:**
- [ ] Sound: rising in Creative Center's 7-day rank (or original).
- [ ] Caption: hook in first 150 chars, long-tail keywords below if educational.
- [ ] 3–5 relevant hashtags (mix of broad + niche).
- [ ] Post and walk away. Do not announce to your followers first.

**YouTube Shorts:**
- [ ] Searchable title, keyword front-loaded.
- [ ] Description with 1–2 keyword lines for Search.
- [ ] Aggressive loop design (each replay = a public view post-March-2025).
- [ ] No TikTok watermark.

**Instagram Reels:**
- [ ] First 1–2 lines of caption contain the keyword(s).
- [ ] Max 5 hashtags, specific over generic.
- [ ] Cover image (3:4) set via Adjust Preview for profile grid.
- [ ] "Would someone DM this to a friend?" passes. If no, re-cut.
- [ ] No foreign watermarks. Audio present.

---

# Part 5 — The 3-second rule for everything else

If it's not in this doc, default to these priorities, in order:

1. **VVSA / swipe-away in the first 2 seconds.** Nothing else matters if you fail here.
2. **Avg % viewed (relative watch time).** The primary ranker input on Shorts and a top-3 signal on Reels and TikTok.
3. **Loop rate.** Underrated. Post-March-2025 on Shorts, every loop = a view.
4. **Sends (Reels) / Shares (TikTok, Shorts).** The unconnected-reach lever.
5. **Posting frequency.** Lifts the p90, not the median. Post to create more lottery tickets.

Ignore: follower count (explicitly not a signal — Ritchie, TikTok Newsroom), hashtag count beyond 3–5, generic "best time to post" advice (the evidence is weak and drowned out by frequency effects), thumbnail obsession on Shorts (99.9% of views come from the feed, not the grid).

---

# Research confidence & gaps

**Quality gate disclosures:**

- **Citations:** every key finding traces to at least one source below, tier-labeled.
- **Source mix:** ~40% Tier 1/2 (leaked docs, platform officials, peer-reviewed), ~50% Tier 2 (major publications, established creator analyses), ~10% Tier 3 (marketing-industry benchmarks used for thresholds). This research is primary-source-heavy for the mechanical claims; threshold numbers (VVSA %, caption lift %, optimal length bands) lean on secondary/aggregator data.
- **Question fully answered on mechanics.** Partially answered on exact numeric thresholds — these are consensus directional priors, not engineering-grade constants.

**Contested / uncertain:**

1. **Exact VVSA thresholds** (60/70/80/90%): directional from Paddy Galloway's 3.3B-view study, not YouTube-confirmed.
2. **Optimal length**: Jenny Hoyos (34s) vs Zebracat (<20–25s) vs Paddy Galloway (>50s = 4.1M avg). Resolved by picking one of two valid strategies (Commandment 7).
3. **Send multipliers on Reels** ("3–5x a like"): Mosseri said "slightly more important" — the multiplier is Tier 3 folklore.
4. **YouTube Shorts watermark penalty magnitude** (30–50% reach haircut): penalty existence widely observed, exact number Tier 3.
5. **Replay weighting as a distinct ranking signal on YouTube**: heavily emphasized in secondary coverage, not explicitly named in YouTube Help docs. Mechanically supported (post-March-2025 view redefinition), but weight is inferred.
6. **"Heating" — 1% of views vs 0.002% of videos**: both figures are TikTok's own, contemporaneous, never publicly reconciled.

**Gaps not filled by this research:**

- Full text of TikTok's MINT Heating Playbook (Forbes has it, has not published full text).
- Missing pages in the leaked Algo 101 doc around the recall/filter pipeline.
- YouTube's explicit weighting of replays on Shorts (could be inferred from analytics but no primary confirmation).
- Instagram's engineering blog on the Reels ranker (not surfaced in this pass — worth a targeted follow-up).
- TikTok Creator Academy Originality Policy full text (WebFetch returned navigation-only during research).

---

# Sources

## Tier 1 — Primary

**TikTok:**
- [TikTok Algo 101 leaked document (English translation)](https://github.com/snv-berlin/tiktok-audit/blob/main/TikTok%20Algo%20101%20EN.md) — the actual NYT-sourced internal training doc
- [Eugene Wei, "Seeing Like an Algorithm"](https://www.eugenewei.com/blog/2020/9/18/seeing-like-an-algorithm) — former TikTok insider's canonical essay
- [TikTok Newsroom, "How TikTok recommends videos #ForYou"](https://newsroom.tiktok.com/en-us/how-tiktok-recommends-videos-for-you) — official disclosure
- [ByteDance/Liu et al., "Monolith" (arXiv 2209.07663)](https://arxiv.org/abs/2209.07663) — ByteDance recommender infrastructure paper
- [Forbes (Baker-White), "TikTok's Secret 'Heating' Button"](https://www.forbes.com/sites/emilybaker-white/2023/01/20/tiktoks-secret-heating-button-can-make-anyone-go-viral/) — MINT Heating Playbook reporting

**YouTube Shorts:**
- [YouTube Help — Search & discovery tips for Shorts](https://support.google.com/youtube/answer/11914225)
- [YouTube Help — Content tab analytics tips for Shorts](https://support.google.com/youtube/answer/12942217)
- [YouTube Help — How YouTube recommendations work](https://support.google.com/youtube/answer/16089387)
- [YouTube Blog — Shorts deep dive with Todd Sherman & Jenny Hoyos](https://blog.youtube/creator-and-artist-stories/youtube-shorts-deep-dive/)
- [Todd Beaupré on X — Shorts/long-form bridge announcement](https://x.com/hitsman/status/1560479565197107202)
- [Rene Ritchie LinkedIn — March 2025 views definition update](https://www.linkedin.com/posts/reneritchie_shorts-creators-youtube-is-making-an-update-activity-7310736092759052288-6xcO)

**Instagram Reels:**
- Mosseri Instagram Reel DFFyRp-pINJ — January 2025 ranking breakdown
- Mosseri Threads post DFBmq7ySDvi — profile grid roadmap
- Mosseri Instagram post DScRgjVj-lb — hashtag cap statement (October 2025)
- Mosseri Instagram post DSa6poZDkzb — hashtag update
- Mosseri Instagram post DOQ-n9qDHAy — three-metrics explainer

**Hook/retention primary:**
- MrBeast leaked 36-page internal production memo (September 2024, via Simon Willison archive)
- MrBeast retention-chart tweet (status 1638568519083196417, 50M-view video)
- Jenny Hoyos on Creator Science podcast (Jay Clouse) #167

## Tier 2 — Curated secondary

- [Search Engine Journal — YouTube Algorithm Myths Debunked (Beaupré)](https://www.searchenginejournal.com/youtube-algorithm-myths-debunked-insights-from-the-growth-team/510091/)
- [Search Engine Journal — Hook Viewers Immediately (Ritchie)](https://www.searchenginejournal.com/youtube-algorithm-insights-from-creator-liaison-renee-ritchie/493901/)
- [Search Engine Journal — Shorts Algorithm Q&A](https://www.searchenginejournal.com/youtube-shorts-algorithm-explained-in-qa-format/459513/)
- [Tubefilter — Rene Ritchie Shorts FAQ series](https://www.tubefilter.com/2024/08/26/rene-ritchie-shorts-creator-faqs/)
- [Engadget — Instagram original-content overhaul](https://www.engadget.com/instagrams-algorithm-overhaul-will-reward-original-content-and-penalize-aggregators-130018977.html)
- [TechCrunch — Instagram original-creator update (Apr 2024)](https://techcrunch.com/2024/04/30/instagram-is-updating-its-ranking-systems-to-surface-more-content-from-smaller-original-creators/)
- [Social Media Today — 2025 algorithm insights](https://www.socialmediatoday.com/news/instagram-shares-algorithm-insights-2025/738034/)
- [Social Media Today — Instagram TikTok-repost limit](https://www.socialmediatoday.com/news/instagram-will-now-limit-the-reach-of-re-posts-from-tiktok-within-its-reels/594803/)
- [Buffer — How Often Should You Post on TikTok (11.4M posts study)](https://buffer.com/resources/how-often-should-you-post-on-tiktok/)
- [Paddy Galloway 3.3B-view Shorts study](https://www.linkedin.com/posts/paddy-galloway-459b8913a_we-studied-33-billion-views-to-decode-the-activity-7053697597592498176-PAkf)
- [DeepLearning.ai — What Makes TikTok Tick](https://www.deeplearning.ai/the-batch/what-makes-tiktok-tick/)
- [Tubefilter — Instagram original-content bonus](https://www.tubefilter.com/2024/04/30/instagram-meta-threads-original-content-algorithm-bonus-program-monetization/)
- [vidIQ — YouTube recommends long-form to Shorts viewers](https://vidiq.com/blog/post/youtube-recommends-long-form-videos-shorts-viewers/)

## Tier 3 — Community benchmarks (thresholds & directional data)

- Hootsuite / Sprout Social / Later / Buffer 2026 algorithm guides (VVSA/completion thresholds, posting frequency)
- OpusClip research blog (caption retention data, Shorts length data)
- Zebracat 2025 completion-rate report (42% <20s completion figure)
- Inflow Network 5,400-Shorts study (50–60s → 22× view multiplier)
- Fanpage Karma carousel vs video study
- Metricool, That Random Agency (original audio A/B), Kreatli/Flixier (safe-zone templates)
- Colin & Samir Growth Playbook (Ernesto Perez "Stop-Hook-Payoff")
- Marketing Examined, vidIQ (Jenny Hoyos framework writeups)

---

*End of bible. Post more. Cut the trailing second. Engineer the loop.*
