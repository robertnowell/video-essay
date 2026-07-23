#!/usr/bin/env bash
# video-essay plugin — SessionStart hook
# 1. Python 3.12+ check
# 2. Hash-gated venv install
# 3. Credential bridge: CLAUDE_PLUGIN_OPTION_* → clean names via CLAUDE_ENV_FILE
# 4. Resolve EPISODES_DIR (create if missing)
# 5. Emit status JSON
set -euo pipefail

PLUGIN_ROOT="${CLAUDE_PLUGIN_ROOT:?CLAUDE_PLUGIN_ROOT not set}"
PLUGIN_DATA="${CLAUDE_PLUGIN_DATA:?CLAUDE_PLUGIN_DATA not set}"

VENV_DIR="$PLUGIN_DATA/venv"
HASH_FILE="$PLUGIN_DATA/.deps-hash"

mkdir -p "$PLUGIN_DATA"

# --- 1. Python 3.12+ check ---
PYTHON_BIN=""
for candidate in python3.12 python3.13 python3; do
  if command -v "$candidate" >/dev/null 2>&1; then
    V=$("$candidate" --version 2>&1 | grep -oE '[0-9]+\.[0-9]+' | head -1)
    MAJ=$(echo "$V" | cut -d. -f1)
    MIN=$(echo "$V" | cut -d. -f2)
    if [ "$MAJ" -ge 3 ] && [ "$MIN" -ge 12 ]; then
      PYTHON_BIN="$(command -v "$candidate")"
      break
    fi
  fi
done

if [ -z "$PYTHON_BIN" ]; then
  echo '{"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":"video-essay ERROR: Python 3.12+ not found. Install via `brew install python@3.12` or pyenv, then restart Claude Code."}}'
  exit 0
fi

# --- 2. Hash-gated venv reinstall ---
CURRENT_HASH=$(find "$PLUGIN_ROOT/pipeline" "$PLUGIN_ROOT/pyproject.toml" \( -name '*.py' -o -name '*.toml' \) 2>/dev/null | sort | xargs cat 2>/dev/null | shasum -a 256 | cut -d' ' -f1 || echo "none")
CACHED_HASH=""
[ -f "$HASH_FILE" ] && CACHED_HASH=$(cat "$HASH_FILE")

if [ "$CURRENT_HASH" != "$CACHED_HASH" ] || [ ! -d "$VENV_DIR/bin" ]; then
  echo "video-essay: installing dependencies (may take ~45s on first run)..." >&2
  "$PYTHON_BIN" -m venv "$VENV_DIR" 2>/dev/null || true
  "$VENV_DIR/bin/pip" install --quiet --disable-pip-version-check --upgrade pip >/dev/null 2>&1 || true
  "$VENV_DIR/bin/pip" install --quiet --disable-pip-version-check --force-reinstall "$PLUGIN_ROOT" 2>&1 | tail -5 >&2 || {
    echo '{"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":"video-essay ERROR: pip install failed. Check Python version and network, then restart."}}'
    exit 0
  }
  echo "$CURRENT_HASH" > "$HASH_FILE"
fi

# --- 3. Bridge credentials to standard env var names ---
# $CLAUDE_ENV_FILE is sourced into every Bash call for the session, so
# os.environ["ZAPCAP_API_KEY"] in Python scripts just works without code changes.
if [ -n "${CLAUDE_ENV_FILE:-}" ]; then
  {
    [ -n "${CLAUDE_PLUGIN_OPTION_ZAPCAP_API_KEY:-}" ] && \
      echo "export ZAPCAP_API_KEY=\"${CLAUDE_PLUGIN_OPTION_ZAPCAP_API_KEY}\""
    [ -n "${CLAUDE_PLUGIN_OPTION_ELEVENLABS_API_KEY:-}" ] && \
      echo "export ELEVENLABS_API_KEY=\"${CLAUDE_PLUGIN_OPTION_ELEVENLABS_API_KEY}\""
    [ -n "${CLAUDE_PLUGIN_OPTION_GEMINI_API_KEY:-}" ] && \
      echo "export GEMINI_API_KEY=\"${CLAUDE_PLUGIN_OPTION_GEMINI_API_KEY}\""
    [ -n "${CLAUDE_PLUGIN_OPTION_OPENAI_API_KEY:-}" ] && \
      echo "export OPENAI_API_KEY=\"${CLAUDE_PLUGIN_OPTION_OPENAI_API_KEY}\""
    [ -n "${CLAUDE_PLUGIN_OPTION_UPLOADPOST_API_KEY:-}" ] && \
      echo "export UPLOADPOST_API_KEY=\"${CLAUDE_PLUGIN_OPTION_UPLOADPOST_API_KEY}\""
    [ -n "${CLAUDE_PLUGIN_OPTION_UPLOADPOST_USER:-}" ] && \
      echo "export UPLOADPOST_USER=\"${CLAUDE_PLUGIN_OPTION_UPLOADPOST_USER}\""
    [ -n "${CLAUDE_PLUGIN_OPTION_GOOGLE_CLIENT_ID:-}" ] && \
      echo "export GOOGLE_CLIENT_ID=\"${CLAUDE_PLUGIN_OPTION_GOOGLE_CLIENT_ID}\""
    [ -n "${CLAUDE_PLUGIN_OPTION_GOOGLE_CLIENT_SECRET:-}" ] && \
      echo "export GOOGLE_CLIENT_SECRET=\"${CLAUDE_PLUGIN_OPTION_GOOGLE_CLIENT_SECRET}\""
    # EPISODES_DIR is handled below — resolved with default before export.
    echo "export VE_VENV=\"${VENV_DIR}\""
    echo "export VE_PLUGIN_ROOT=\"${PLUGIN_ROOT}\""
  } >> "$CLAUDE_ENV_FILE"
fi

# --- 4. Resolve EPISODES_DIR (default when blank, expand tilde, create if missing) ---
EPISODES_DIR_RAW="${CLAUDE_PLUGIN_OPTION_EPISODES_DIR:-}"
EPISODES_MSG=""
if [ -z "$EPISODES_DIR_RAW" ]; then
  # Default: $CLAUDE_PLUGIN_DATA/episodes — per-user, survives plugin updates.
  EPISODES_DIR_RESOLVED="$PLUGIN_DATA/episodes"
  EPISODES_MSG=" (default)"
else
  # expand ~ to $HOME for user-provided paths
  EPISODES_DIR_RESOLVED="${EPISODES_DIR_RAW/#\~/$HOME}"
fi
if [ ! -d "$EPISODES_DIR_RESOLVED" ]; then
  mkdir -p "$EPISODES_DIR_RESOLVED" 2>/dev/null || true
  EPISODES_MSG="${EPISODES_MSG:+$EPISODES_MSG, }created"
  [ -z "$EPISODES_MSG" ] && EPISODES_MSG=" (created)"
fi
# Write the resolved value to the env file so pipeline scripts see it.
[ -n "${CLAUDE_ENV_FILE:-}" ] && echo "export EPISODES_DIR=\"$EPISODES_DIR_RESOLVED\"" >> "$CLAUDE_ENV_FILE"

# --- 5. Status line ---
EP_COUNT=0
if [ -n "$EPISODES_DIR_RESOLVED" ] && [ -d "$EPISODES_DIR_RESOLVED" ]; then
  EP_COUNT=$(find "$EPISODES_DIR_RESOLVED" -maxdepth 1 -mindepth 1 -type d 2>/dev/null | wc -l | tr -d ' ')
fi

echo "{\"hookSpecificOutput\":{\"hookEventName\":\"SessionStart\",\"additionalContext\":\"video-essay ready: ${EP_COUNT} episodes in ${EPISODES_DIR_RESOLVED:-<unset>}${EPISODES_MSG}. Use /video-essay to start or resume.\"}}"
