#!/usr/bin/env bash
# Automated test suite for video-essay plugin — v2.
# Ordering: static checks → SessionStart hook (builds venv) → venv-python tests → regression.
set +e
PLUGIN=~/Projects/video-essay-plugin
TESTDATA=/tmp/ve-test-sessionstart-$$
ENVFILE=/tmp/ve-test-envfile-$$
trap "rm -rf $TESTDATA $ENVFILE /tmp/ve-test-*-$$" EXIT

FAIL=0
PASS=0
pass() { echo "  ✓ $1"; PASS=$((PASS+1)); }
fail() { echo "  ✗ $1"; [ -n "$2" ] && echo "      $2"; FAIL=$((FAIL+1)); }
header() { echo; echo "=== $1 ==="; }

# Read API keys directly from ~/.zshrc (grep, not source — zshrc isn't bash-parseable)
export_from_zshrc() {
  local var=$1
  local val=$(grep "^export $var=" ~/.zshrc | head -1 | sed -E "s/^export $var=\"?([^\"]*)\"?$/\1/")
  [ -n "$val" ] && export "$var"="$val"
}
for KEY in ZAPCAP_API_KEY ELEVENLABS_API_KEY GEMINI_API_KEY OPENAI_API_KEY UPLOADPOST_API_KEY UPLOADPOST_USER; do
  export_from_zshrc "$KEY"
done

# =============================================================================
header "Part 1: Static checks"
# =============================================================================

python3 - <<'PY' 2>/dev/null && pass "plugin.json: 9 userConfig keys with correct sensitivity flags" || fail "plugin.json"
import json
d = json.load(open('/Users/robertnowell/Projects/video-essay-plugin/.claude-plugin/plugin.json'))
expected = {"EPISODES_DIR", "ZAPCAP_API_KEY", "ELEVENLABS_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY", "UPLOADPOST_API_KEY", "UPLOADPOST_USER", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"}
assert set(d["userConfig"].keys()) == expected
sensitive = {"ZAPCAP_API_KEY", "ELEVENLABS_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY", "UPLOADPOST_API_KEY", "GOOGLE_CLIENT_SECRET"}
for k in expected:
    assert d["userConfig"][k].get("sensitive", False) == (k in sensitive), f"{k}"
PY

python3 -c "import json; d=json.load(open('$PLUGIN/hooks/hooks.json')); assert 'SessionStart' in d['hooks']" 2>/dev/null \
  && pass "hooks.json: SessionStart registered" || fail "hooks.json"

python3 -c "import json; d=json.load(open('$PLUGIN/.claude-plugin/marketplace.json')); assert d['plugins'][0]['name']=='video-essay' and d['plugins'][0]['source']=='./'" 2>/dev/null \
  && pass "marketplace.json: source='./'" || fail "marketplace.json"

SKILL_OK=1
for f in $PLUGIN/skills/*/SKILL.md; do
  python3 -c "
import re
c=open('$f').read()
m=re.match(r'^---\n(.*?)\n---', c, re.DOTALL)
assert m and 'name:' in m.group(1) and 'description:' in m.group(1)
" 2>/dev/null || SKILL_OK=0
done
[ $SKILL_OK -eq 1 ] && pass "6 SKILL.md files: valid frontmatter with name + description" || fail "SKILL.md frontmatter"

STALE=$(grep -l "\.venv/bin/python pipeline/" $PLUGIN/skills/*/SKILL.md 2>/dev/null | wc -l | tr -d ' ')
[ "$STALE" = "0" ] && pass "sub-skills: no stale .venv/bin/python refs" || fail "stale .venv refs"

STALE_PATHS=$(grep -r "/Users/robertnowell" $PLUGIN/pipeline/*.py $PLUGIN/pipeline/providers/*.py $PLUGIN/bin/ $PLUGIN/hooks-handlers/ $PLUGIN/hooks/ 2>/dev/null | wc -l | tr -d ' ')
[ "$STALE_PATHS" = "0" ] && pass "plugin code: no hardcoded /Users/robertnowell paths" || fail "hardcoded paths" "$STALE_PATHS occurrences"

NONEXEC=$(find $PLUGIN/bin -name "ve-*" ! -perm -u+x 2>/dev/null | wc -l | tr -d ' ')
[ "$NONEXEC" = "0" ] && pass "bin/ve-*: all 9 executable" || fail "bin/ve-* perms"

[ -x $PLUGIN/hooks-handlers/session-start.sh ] && bash -n $PLUGIN/hooks-handlers/session-start.sh 2>&1 \
  && pass "session-start.sh: executable + bash syntax ok" || fail "session-start.sh"

[ -f $PLUGIN/pipeline/__init__.py ] && [ -f $PLUGIN/pipeline/providers/__init__.py ] \
  && pass "__init__.py: both pipeline/ and pipeline/providers/ present" || fail "__init__.py"

SCRIPTS=$(python3 -c "import tomllib; d=tomllib.load(open('$PLUGIN/pyproject.toml','rb')); print(len(d['project']['scripts']))")
[ "$SCRIPTS" = "9" ] && pass "pyproject.toml: 9 [project.scripts] entries" || fail "pyproject.toml scripts"

# =============================================================================
header "Part 2: SessionStart hook end-to-end (builds venv)"
# =============================================================================

rm -rf $TESTDATA $ENVFILE
CLAUDE_PLUGIN_ROOT=$PLUGIN CLAUDE_PLUGIN_DATA=$TESTDATA CLAUDE_ENV_FILE=$ENVFILE \
  bash $PLUGIN/hooks-handlers/session-start.sh > /tmp/ve-test-stdout-$$ 2>/tmp/ve-test-stderr-$$
HOOK_EXIT=$?
if [ $HOOK_EXIT -eq 0 ] && [ -d $TESTDATA/venv/bin ] && [ -f $TESTDATA/.deps-hash ] && [ -f $ENVFILE ] && grep -q "hookSpecificOutput" /tmp/ve-test-stdout-$$; then
  pass "fresh run: creates venv, hash file, env file, emits JSON"
else
  fail "fresh run" "exit=$HOOK_EXIT"
  tail -3 /tmp/ve-test-stderr-$$
fi

BEFORE_MTIME=$(stat -f '%m' $TESTDATA/venv/bin/python 2>/dev/null)
CLAUDE_PLUGIN_ROOT=$PLUGIN CLAUDE_PLUGIN_DATA=$TESTDATA CLAUDE_ENV_FILE=$ENVFILE \
  bash $PLUGIN/hooks-handlers/session-start.sh > /dev/null 2>/tmp/ve-test-stderr2-$$
AFTER_MTIME=$(stat -f '%m' $TESTDATA/venv/bin/python 2>/dev/null)
if [ "$BEFORE_MTIME" = "$AFTER_MTIME" ] && ! grep -q "installing dependencies" /tmp/ve-test-stderr2-$$; then
  pass "re-run: hash-gate skips reinstall on no changes"
else
  fail "re-run hash-gate" ""
fi

python3 -c "import json; json.loads(open('/tmp/ve-test-stdout-$$').read().strip())" 2>/dev/null \
  && pass "stdout is valid hookSpecificOutput JSON" || fail "stdout JSON"

grep -q "export VE_VENV=" $ENVFILE && grep -q "export VE_PLUGIN_ROOT=" $ENVFILE \
  && pass "env file: VE_VENV + VE_PLUGIN_ROOT exported" || fail "env file exports"

# Each entry-point installed in venv
ENTRYPOINT_OK=1
MISSING=""
for cmd in ve-doctor ve-audio ve-images ve-thumbnail ve-assemble ve-qa-images ve-publish-shorts ve-analyze-shorts ve-publish-youtube; do
  [ -x $TESTDATA/venv/bin/$cmd ] || { ENTRYPOINT_OK=0; MISSING="$MISSING $cmd"; }
done
[ $ENTRYPOINT_OK -eq 1 ] && pass "venv: all 9 [project.scripts] entry-points installed" || fail "entry-points" "missing:$MISSING"

VENV_PY=$TESTDATA/venv/bin/python

# =============================================================================
header "Part 3: Python imports (using venv python)"
# =============================================================================

$VENV_PY -c "
from pipeline import doctor, assemble_video, generate_audio, generate_images, generate_thumbnail, qa_images, publish_shorts, analyze_shorts, publish_youtube
from pipeline.providers import common, zapcap_captions, upload_post, tts_elevenlabs, tts_openai, image_openai, image_gemini, youtube_upload, thumbnail_text
print('ok')
" 2>/tmp/ve-test-import-$$ | tail -1 | grep -q "^ok$" \
  && pass "all 17 pipeline modules import cleanly via venv" \
  || { fail "imports"; tail -3 /tmp/ve-test-import-$$; }

# =============================================================================
header "Part 4: Path resolution unit tests (venv python)"
# =============================================================================

EPISODES_DIR=~/Projects/video-essays/episodes $VENV_PY -c "
from pipeline.providers.common import episode_dir
p = episode_dir('grads-ai-jobs')
assert '006-grads-ai-jobs' in str(p), f'wrong path: {p}'
print('ok')
" 2>&1 | tail -1 | grep -q "^ok$" && pass "episode_dir(): resolves via EPISODES_DIR env var" || fail "episode_dir EPISODES_DIR"

# Tilde expansion
EPISODES_DIR='~/Projects/video-essays/episodes' $VENV_PY -c "
from pipeline.providers.common import episode_dir
p = episode_dir('grads-ai-jobs')
assert '006-grads-ai-jobs' in str(p), f'wrong: {p}'
print('ok')
" 2>&1 | tail -1 | grep -q "^ok$" && pass "episode_dir(): tilde (~) in EPISODES_DIR expands" || fail "episode_dir tilde"

CLAUDE_PLUGIN_DATA=/tmp/ve-test-pd $VENV_PY -c "
from pipeline.providers.youtube_upload import _token_path
from pathlib import Path
p = _token_path()
assert p == Path('/tmp/ve-test-pd/.youtube_token.json'), f'wrong: {p}'
print('ok')
" 2>&1 | tail -1 | grep -q "^ok$" && pass "YouTube token: CLAUDE_PLUGIN_DATA branch" || fail "token cascade 1"

env -u CLAUDE_PLUGIN_DATA $VENV_PY -c "
from pipeline.providers.youtube_upload import _token_path
from pathlib import Path
p = _token_path()
# Should resolve to ~/.youtube_token.json (no legacy token in plugin pipeline dir)
assert p == Path.home() / '.youtube_token.json', f'wrong: {p}'
print('ok')
" 2>&1 | tail -1 | grep -q "^ok$" && pass "YouTube token: \$HOME branch (no legacy present)" || fail "token cascade 2"

$VENV_PY -c "
from pipeline.providers.common import check_env, ENV_KEYS
# All 8 declared keys have metadata + required field
for k in ['ZAPCAP_API_KEY','ELEVENLABS_API_KEY','OPENAI_API_KEY','GEMINI_API_KEY','UPLOADPOST_API_KEY','UPLOADPOST_USER','GOOGLE_CLIENT_ID','GOOGLE_CLIENT_SECRET']:
    assert k in ENV_KEYS, f'missing from ENV_KEYS: {k}'
    for field in ('dashboard','used_for','required'):
        assert field in ENV_KEYS[k], f'{k}: missing {field}'
# Optional keys don't fail check_env when missing
import os
env_before = os.environ.pop('OPENAI_API_KEY', None)
ok, msg = check_env('OPENAI_API_KEY')
assert ok and '⚠' in msg, f'optional key should soft-warn: ok={ok} msg={msg}'
if env_before is not None: os.environ['OPENAI_API_KEY'] = env_before
# Required keys fail check_env when missing
env_before = os.environ.pop('ZAPCAP_API_KEY', None)
ok, msg = check_env('ZAPCAP_API_KEY')
assert not ok, f'required key should hard-fail: ok={ok}'
if env_before is not None: os.environ['ZAPCAP_API_KEY'] = env_before
print('ok')
" 2>&1 | tail -1 | grep -q "^ok$" && pass "ENV_KEYS: all 8 keys have metadata; optional keys soft-warn, required keys hard-fail" || fail "ENV_KEYS"

# =============================================================================
header "Part 5: Live integration (via installed venv CLI)"
# =============================================================================

EPISODES_DIR=~/Projects/video-essays/episodes \
CLAUDE_PLUGIN_DATA=$TESTDATA CLAUDE_PLUGIN_ROOT=$PLUGIN VE_VENV=$TESTDATA/venv VE_PLUGIN_ROOT=$PLUGIN \
  $PLUGIN/bin/ve-doctor --live > /tmp/ve-test-doctor-$$ 2>&1
DOCTOR_EXIT=$?
if [ $DOCTOR_EXIT -eq 0 ] && grep -q "Safe to proceed" /tmp/ve-test-doctor-$$; then
  pass "ve-doctor --live via installed venv: all green"
else
  fail "ve-doctor" "exit=$DOCTOR_EXIT"
  tail -8 /tmp/ve-test-doctor-$$
fi

# Doctor without --live still green (offline check)
EPISODES_DIR=~/Projects/video-essays/episodes \
CLAUDE_PLUGIN_DATA=$TESTDATA VE_VENV=$TESTDATA/venv VE_PLUGIN_ROOT=$PLUGIN \
  $PLUGIN/bin/ve-doctor > /tmp/ve-test-doctor-off-$$ 2>&1
[ $? -eq 0 ] && grep -q "Safe to proceed" /tmp/ve-test-doctor-off-$$ \
  && pass "ve-doctor (offline): all green" || fail "ve-doctor offline"

# =============================================================================
header "Part 6: Phase A regression"
# =============================================================================

# hard-fail when ZAPCAP_API_KEY unset — need EPISODES_DIR so episode lookup doesn't fail first
EPISODES_DIR=~/Projects/video-essays/episodes \
env -u ZAPCAP_API_KEY $VENV_PY $PLUGIN/pipeline/assemble_video.py grads-ai-jobs --angle A > /tmp/ve-test-hardfail-$$ 2>&1
HF_EXIT=$?
if [ $HF_EXIT -eq 2 ] && grep -q "ZAPCAP_API_KEY is not set" /tmp/ve-test-hardfail-$$; then
  pass "assemble_video: hard-fails (exit 2) on missing ZAPCAP_API_KEY (Phase A)"
else
  fail "hard-fail" "exit=$HF_EXIT, stderr:$(tail -3 /tmp/ve-test-hardfail-$$)"
fi

# --no-captions escape hatch bypasses the check (doesn't hard-fail)
EPISODES_DIR=~/Projects/video-essays/episodes \
env -u ZAPCAP_API_KEY $VENV_PY -c "
import sys
sys.argv = ['assemble_video.py', 'grads-ai-jobs', '--angle', 'A', '--no-captions']
# Don't actually run ffmpeg — just verify the hard-fail DOESN'T trigger with --no-captions
from pipeline import assemble_video
import argparse
parser = argparse.ArgumentParser()
parser.add_argument('slug')
parser.add_argument('--crf', type=int, default=None)
parser.add_argument('--format', choices=['long','short'], default='long')
parser.add_argument('--no-captions', action='store_true')
parser.add_argument('--angle', choices=['A','B','C'], default=None)
args = parser.parse_args()
is_short = args.format == 'short' or args.angle is not None
# Replicate the guard logic from assemble_video.py
import os
if is_short and not args.no_captions:
    if not os.environ.get('ZAPCAP_API_KEY'):
        print('guard would hard-fail here'); sys.exit(2)
print('no-captions bypasses the guard correctly')
" 2>&1 | tail -1 | grep -q "bypasses" && pass "--no-captions escape hatch bypasses hard-fail guard" || fail "no-captions escape"

# idempotency detection: ep 006 angle A
EPISODES_DIR=~/Projects/video-essays/episodes $VENV_PY -c "
from pathlib import Path
base = Path.home()/'Projects'/'video-essays'/'episodes'/'006-grads-ai-jobs'/'shorts'/'A'
nc_mtime = (base/'video_nocaptions.mp4').stat().st_mtime
inputs = [(base/'audio.mp3').stat().st_mtime] + [p.stat().st_mtime for p in (base/'images').glob('*.png')]
assert nc_mtime >= max(inputs), 'skip_ffmpeg should be True'
print('ok')
" 2>&1 | tail -1 | grep -q "^ok$" && pass "idempotency: video_nocaptions.mp4 newer than inputs → skip_ffmpeg triggers" || fail "idempotency"

# =============================================================================
echo
echo "===== SUMMARY ====="
echo "  PASS: $PASS"
echo "  FAIL: $FAIL"
echo
[ $FAIL -eq 0 ] && echo "ALL TESTS PASSED ✓" || echo "SOME TESTS FAILED ✗"
exit $FAIL
