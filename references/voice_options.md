# ElevenLabs voice options for the video-essay pipeline

Running list of voice IDs tested or known to work, so future episodes can consult this without re-testing from scratch. Each entry notes whether it is a *premade* voice (works on any ElevenLabs plan including Free) or a *library* voice (requires a paid plan for API access — Free tier returns `402 paid_plan_required`).

Samples for episode 001's shortlist are at `episodes/001-klein-blue/voice_samples/` — same phrase, same voice settings, A/B comparable.

---

## Episode 001 (klein-blue) final pick

**James Dean** — `d9tzkwmOSCqZGcUH4clQ` — library voice — *selected 2026-04-11*

Identified by Robert. Used as the Klein 001 narrator. Library voice, so the account must be on a paid plan for the API to render it. Sample: `episodes/001-klein-blue/voice_samples/voice_d9tzkwmO.mp3`.

---

## Premade voices (verified, work on any plan)

These are hard-coded in `pipeline/config.toml` comments and confirmed via live API calls. Safe to use without a paid subscription.

| Name    | ID                     | Character                                    |
|---------|------------------------|----------------------------------------------|
| Adam    | `JBFqnCBsd6RMkjVDRZzb` | deep male, classic audiobook register         |
| Brian   | `nPczCjzI2devNBz1zQrb` | warm male, narrator register (klein 001 sample: `brian.mp3`) |
| Charlie | `IKne3meq5aSn9XLyUdCD` | casual natural male                           |
| Daniel  | `onwK4e9ZLuTAKqWW03F9` | authoritative male, British (klein 001 sample: `daniel.mp3`) |
| Rachel  | `21m00Tcm4TlvDq8ikWAM` | warm female                                   |

## Library voices (tested, require paid plan)

Tested against the Klein opening phrase on 2026-04-11 after Robert upgraded the subscription. These are user-curated shared voices from the ElevenLabs library, not premade. Each requires a paid plan.

| Name         | ID                     | Sample                                       | Fit notes                                    |
|--------------|------------------------|----------------------------------------------|----------------------------------------------|
| James Dean   | `d9tzkwmOSCqZGcUH4clQ` | `voice_d9tzkwmO.mp3`                         | **Klein 001 pick** — Robert rated it the best of the shortlist. |
| *unknown*    | `a1TnjruAs5jTzdrjL8Vd` | `voice_a1TnjruA.mp3`                         | Tested; name not yet identified — Robert supplied ID without a label. |
| *unknown*    | `LZAcK8Cx5QjdQhfBsJQZ` | `voice_LZAcK8Cx.mp3`                         | Tested; name not yet identified — Robert supplied ID without a label. |

**Next action:** get Robert to name the two unlabeled library voices, or widen the `yt` API key scope to include `voices_read` so Claude can query `client.voices.get(voice_id)` directly and pull the names from the API. Current key has `text_to_speech` only.

---

## How to test a new voice

Short test phrase for consistent A/B across voices (matches the existing samples):

```
"Your screen is showing you a color right now."
```

Same phrase, same `VoiceSettings(stability=0.50, similarity_boost=0.75, style=0.35, use_speaker_boost=True)`, same `eleven_multilingual_v2` model. Save each sample to `episodes/<slug>/voice_samples/<voice_label>.mp3`.

## API key scope requirements

The current `yt` API key has only `text_to_speech` scope. Consequences:

- **Can:** call `client.text_to_speech.convert(...)` to generate audio.
- **Cannot:** call `client.voices.get(...)` or `client.voices.get_all()` to browse or name voices. All `voices_*` endpoints return `401 missing_permissions: voices_read`.
- **Cannot:** call `client.user.get()` to check subscription or quota — returns `401 missing_permissions: user_read`.

To fully enable voice exploration from Claude, go to **ElevenLabs → Account → API Keys → edit the `yt` key** and add the `voices_read` and optionally `user_read` permissions.

## Quota lessons from episode 001

- API key cap is separate from the subscription tier. The `yt` key started with a 100-char cap and was raised to 1000, which is still insufficient — the Klein script is **8,967 characters** (22 paragraphs). Need the cap at **≥15,000** for the full script with retries.
- Premade voices work on Free tier; library voices require a paid plan (confirmed via `402 paid_plan_required` on the first attempt at James Dean's ID while still on Free).
- ElevenLabs V2 pricing is effectively 1 credit per character (eleven_multilingual_v2 model).
