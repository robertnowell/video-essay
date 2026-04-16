# Environment setup — secrets and binaries

This is the source of truth for every credential and binary the video-essay pipeline needs. If `pipeline/doctor.py` flags something missing, look it up here.

**Preflight:**
```sh
cd ~/Projects/video-essays && source ~/.zshrc
.venv/bin/python pipeline/doctor.py --live
```
Exit 0 = safe to proceed to Stage 5. Exit 2 = fix the reported items first.

## Stage → key reverse index

| Stage | Purpose | Required |
|---|---|---|
| 5b | TTS narration (shorts) | `ELEVENLABS_API_KEY` (default) or `OPENAI_API_KEY` (if `tts_provider=openai`) |
| 5c | Image generation (shorts) | `GEMINI_API_KEY` (default) or `OPENAI_API_KEY` (fallback) + Chrome |
| 5d | Cover render | `GEMINI_API_KEY` |
| 5e | Caption burn-in | `ZAPCAP_API_KEY` |
| 7 | Publish shorts (IG/TikTok) | `UPLOADPOST_API_KEY`, `UPLOADPOST_USER` |
| 7 | Publish shorts (YouTube) | `~/.youtube_token.json` (OAuth, browser flow on first run) |
| 8 | 24h metrics pull | `UPLOADPOST_API_KEY`, `UPLOADPOST_USER`, `~/.youtube_token.json` |
| 10d | TTS narration (long-form) | same as 5b |
| 10e | Image generation (long-form) | same as 5c |
| 10g | Publish long-form | `~/.youtube_token.json` |

---

## API keys

### ZAPCAP_API_KEY

- **Used for:** Stage 5e — animated caption burn-in for shorts (Bible Commandment 3).
- **Get it:** https://app.zapcap.ai → Settings → API Keys
- **Persist:**
  ```sh
  echo 'export ZAPCAP_API_KEY=<paste-here>' >> ~/.zshrc && source ~/.zshrc
  ```
- **What breaks without it:** `assemble_video.py` hard-fails on any short (exit 2). Re-running after setting the key skips ffmpeg and retries only captioning. Escape hatch: `--no-captions` — but this violates Bible Commandment 3 and loses ~50% retention on mute-default platforms (IG Reels, YT Shorts feed).

### ELEVENLABS_API_KEY

- **Used for:** Stage 5b / 10d — TTS narration (default provider).
- **Get it:** https://elevenlabs.io → Profile → API Keys. A key scoped to `text_to_speech` is enough; you don't need `user_read`.
- **Persist:**
  ```sh
  echo 'export ELEVENLABS_API_KEY=<paste-here>' >> ~/.zshrc && source ~/.zshrc
  ```
- **What breaks without it:** `generate_audio.py` fails on first call. Audio is the bottleneck for everything downstream — no audio = no video.

### OPENAI_API_KEY

- **Used for:** Stage 5c / 10e — image generation fallback (when `image_provider=openai`); Stage 5b / 10d when `tts_provider=openai`.
- **Get it:** https://platform.openai.com/api-keys
- **Persist:**
  ```sh
  echo 'export OPENAI_API_KEY=<paste-here>' >> ~/.zshrc && source ~/.zshrc
  ```
- **What breaks without it:** only affects runs that explicitly select OpenAI as TTS or image provider. Default pipeline uses ElevenLabs + Gemini.

### GEMINI_API_KEY

- **Used for:** Stage 5c / 5d / 10e — image + thumbnail generation (default provider).
- **Get it:** https://aistudio.google.com/apikey
- **Persist:**
  ```sh
  echo 'export GEMINI_API_KEY=<paste-here>' >> ~/.zshrc && source ~/.zshrc
  ```
- **What breaks without it:** `generate_images.py` and `generate_thumbnail.py` fail.

### UPLOADPOST_API_KEY

- **Used for:** Stage 7 (publish shorts to Instagram Reels + TikTok), Stage 8 (per-post analytics).
- **Get it:** https://upload-post.com → Account → API Keys. Long-lived JWT (years).
- **Persist:**
  ```sh
  echo 'export UPLOADPOST_API_KEY=<paste-here>' >> ~/.zshrc && source ~/.zshrc
  ```
- **What breaks without it:** no IG/TikTok posting. YouTube publishing and local video assembly still work.

### UPLOADPOST_USER

- **Used for:** identifies which Upload-Post account to post as (supports multi-account setups).
- **Get it:** this is your account slug. Example: `mktg`, `personal`, etc.
- **Persist:**
  ```sh
  echo 'export UPLOADPOST_USER=<your-slug>' >> ~/.zshrc && source ~/.zshrc
  ```
- **What breaks without it:** Upload-Post defaults to `"default"`, which won't match a multi-account setup.

---

## OAuth (YouTube)

### ~/.youtube_token.json

- **Used for:** Stage 7 (short-form YouTube upload), Stage 8 (YouTube Shorts metrics), Stage 10g (long-form upload).
- **Setup:** first run of `publish_youtube.py` or `publish_shorts.py --platform youtube` triggers the browser OAuth flow. Subsequent runs refresh automatically. No manual key-paste required.
- **Scope note:** adding new scopes (e.g., `yt-analytics.readonly`) invalidates the token — the next invocation re-prompts.

---

## Binaries

### ffmpeg + ffprobe

- **Used for:** all video assembly (Stages 5e, 10f) and duration detection.
- **Install:** `brew install ffmpeg`

### Chrome / Chromium

- **Used for:** Stage 5c / 10e — headless HTML-to-PNG rendering for images. `generate_images.py` looks for:
  1. `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`
  2. `/Applications/Chromium.app/Contents/MacOS/Chromium`
  3. `google-chrome` / `chromium` / `chromium-browser` on PATH
- **Install:** download Chrome from https://www.google.com/chrome/

---

## Industry-standard alternative: plugin userConfig

The `~/.zshrc` plaintext-export pattern above is fine for single-machine use but isn't best-practice: all keys sit readable on disk, and a fresh machine / fresh user must repeat this setup manually. The Claude Code industry standard is to declare credentials as `userConfig` fields in a plugin's `plugin.json`, which stores them in the OS keychain and prompts the user at plugin-enable time.

See Phase B of `~/.claude/plans/typed-spinning-gizmo.md` for the migration plan that repackages this pipeline as a Claude Code plugin using that pattern.
