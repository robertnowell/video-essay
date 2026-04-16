# Video Essay Style Guide

Distilled from three reference scripts (Wendover, PolyMatter, Tom Scott). Every script we write should be reviewed against this guide before TTS.

## Hard rules

- **No filler openings.** Banned phrases: "let's dive in," "buckle up," "in this video," "as you may know," "today we're going to talk about," "you won't believe."
- **Specificity over generality.** Every paragraph must name something concrete: a person, a date, a number, an object, a place. If a paragraph has no proper nouns or numbers, rewrite it.
- **One idea per paragraph.** Don't try to do two things in one breath.
- **No recap summaries.** Don't tell the listener what you just told them. Trust them.
- **Opinions allowed, even expected.** The writer has a perspective. Hedged prose is slop.
- **Primary sources named inline** where natural ("Haiml's 2007 conservation study," "Cennini's *Libro dell'Arte*"). Never "studies show."
- **150 wpm target.** 1,400–1,600 words for a 10-minute piece. More than 1,800 is rushed; less than 1,200 is padded.
- **Numbers are load-bearing.** When you use one, use the exact one. "Over 400 hub flights" is slop; "about 150 planes between 10pm and 1am" is voice.

## Cold open (first 20–45 seconds)

The open must earn its place. Study the three models:

### Model A — Wendover: Declarative assertion (no setup)
> "Overnight shipping is an absolute masterpiece of logistics that happens every single night."

Then three superlatives in a row: "FedEx has more planes than Emirates, Etihad, and Qatar Airways combined; DHL delivers to every country in the world including North Korea; and UPS flies to more than double as many destinations as the largest passenger airline."

**Use when:** the topic is hidden-in-plain-sight huge and the audience's default reaction is "huh, I guess I never thought about that." Density of scale does the work.

### Model B — PolyMatter: Setup-subvert
> "For most of the world, the term 'public housing' conjures a clear mental picture: At best, it means uninspired rows of the same drab concrete boxes... And then there's Singapore."

**Use when:** the audience has a strong prior you want to demolish. Establish the wrong frame, detonate it. Intellectually honest — flags immediately that conventional wisdom is the problem.

### Model C — Tom Scott: Self-referential + mystery tease
> "The title of this video won't be exactly right... This is the story of how I made that changing title work, why it used to be a lot easier to make things like that work, and how all this ties in to the White Cliffs of Dover and the end of the universe."

**Use when:** the surface topic is a vehicle for a deeper theme. The mystery tease ("what do the White Cliffs have to do with APIs?") pulls the viewer through the factual middle to reach the philosophical landing.

**Do not use:** a thesis statement as the cold open. A thesis statement is for the back half.

## Stakes

You can state stakes explicitly (PolyMatter: "Can these policies be exported elsewhere?") or let them emerge from accumulation (Wendover: stakes emerge via scale, never named). What you cannot do is skip them.

- If explicit, state them within the first 90 seconds.
- If implicit, the first three facts must make the scale or strangeness obvious.

## Transitions

Three patterns to choose from:

- **Additive/contrastive ("but")** — Wendover. 11 instances of "but..." introducing the next problem. Flows linearly, feels like a logical chain. Best for systems/explainers.
- **Essayistic qualifier ("of course," "naturally," "in truth")** — PolyMatter. Signals chapter-like pivots between sections. Best for four-act structure (problem → history → mechanism → verdict).
- **First-person memory ("I built," "I remember")** — Tom Scott. Binds sections via personal narrative. Best when the argument is an emotional arc, not a logical chain.

Pick one pattern per script and commit. Mixing them reads as unsure.

## Fact density (facts/minute target)

| Mode | Density | Example |
|---|---|---|
| Dense explainer | 8–10 | Wendover |
| Essayistic | 6–7 | PolyMatter |
| Narrative voice | 3–4 | Tom Scott |

Narrative voice compensates for lower fact density with higher emotional density. If you're writing narrative and the emotional density isn't there, you're writing slop.

## Close (the last 30–60 seconds)

This is the highest-leverage moment in the script. Three models, ranked:

### Strongest — Tom Scott: Circular return + cosmic zoom + reframe
Returns to the cold open's concrete premise ("the code will break"), validates it against a bigger frame ("entropy will get us all"), delivers the argument ("that doesn't mean you shouldn't build things anyway"), and closes with a single line that retroactively reframes the whole video ("that code was never the important part").

### Strong — PolyMatter: Verdict + rhetorical question
Restates the thesis, answers the question from the cold open, closes on a pointed rhetorical question or a sharp one-liner ("produce only a weak house soon to fall").

### Weakest — Wendover: Additive + bromide ("time is money")
Don't do this. A factual video needs a consequential close, not a truism. If all you've got is "time is money," the script isn't finished.

**Rule:** The last sentence must re-orient the viewer's sense of the world. Not recap what they learned.

## Voice notes

- First person allowed (Tom Scott uses it constantly; Wendover never does). Pick per episode.
- Jokes allowed. Rhythmic repetition allowed ("much, much, much, much more difficult"). Dry understatement is the house register — not stand-up.
- Sincere moments work if they're earned. "Joy. Wonder. Laughter. Hope." lands because the rest of the script didn't try to be sincere.
- Never perform emotion. Name things precisely and let the listener feel them.

## Rhetorical techniques worth stealing

1. **Zoom to one specific example** — Wendover picks Memphis out of all hubs, then Presque Isle Maine out of all small towns. Specificity is the argument.
2. **Quote legal/primary text directly** — PolyMatter quotes the Land Acquisition Act verbatim. Bureaucratic totality lands harder than paraphrase.
3. **Debunk bad statistics upfront** — PolyMatter spends 30 seconds on why homeownership rate is a misleading stat. Establishes intellectual credibility before the main argument.
4. **Compression via shared knowledge** — Tom Scott: "We all know how that turned out" dismisses Cambridge Analytica in five words. Trust the audience to fill in references.
5. **List as irony** — Tom Scott closes with "Joy. Wonder. Laughter. Hope." One word per breath. Devastating because the buildup was melancholic.
6. **Cultural texture as evidence** — PolyMatter: "locals joke 'Will you marry me?' has been replaced by 'Can we buy a house together?'" Converts abstract policy into lived experience.

## Hard bans (slop markers)

- "Dive in," "unpack," "deep dive," "explore"
- "At the end of the day," "when all is said and done"
- "Buckle up," "get ready," "you won't believe"
- "In today's video," "in this essay," "throughout history"
- "Fascinating," "incredible," "amazing" as adjectives (show, don't tell)
- Asking the viewer to "let me know in the comments"
- "If you enjoyed this video..."
- Any sentence that could be removed without losing information

## Checklist before TTS

- [ ] Cold open passes the "earns its place" test
- [ ] No banned phrases (ctrl-F the list)
- [ ] Every paragraph has a proper noun or a number
- [ ] One idea per paragraph
- [ ] Transitions use one consistent pattern
- [ ] Fact density matches the chosen mode
- [ ] Close re-orients, not recaps
- [ ] Read aloud: does it sound like a person or an LLM?
