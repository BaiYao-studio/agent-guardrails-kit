#!/usr/bin/env bash
# macOS / Linux installer for Agent Guardrails Kit (Antigravity / Codex / Claude Code).
# Pre-validates Python 3.10+, required source files, and existing JSON before mutating anything;
# resolves symlinks before atomic replace; uses resolved python3 path for GUI apps on macOS.

set -euo pipefail

APPEND_RULES_ONLY=0
for arg in "$@"; do
  case "$arg" in
    --append-rules-only) APPEND_RULES_ONLY=1 ;;
    -h|--help)
      echo "Usage: ./install.sh [--append-rules-only]"
      exit 0
      ;;
    *)
      echo "Unknown argument: $arg" >&2
      exit 2
      ;;
  esac
done

KIT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HOOKS_SRC="$KIT_ROOT/hooks"
SCRIPTS_SRC="$KIT_ROOT/scripts"
SKILLS_SRC="$KIT_ROOT/skills"
RULE_TEMPLATE="$KIT_ROOT/templates/GLOBAL_RULES.md"
HOME_DIR="${HOME:?HOME environment variable is required}"

echo "=== Agent Guardrails Kit (macOS / Linux Installer) ==="

if command -v python3 >/dev/null 2>&1; then
  PY_BIN="$(command -v python3)"
elif command -v python >/dev/null 2>&1; then
  PY_BIN="$(command -v python)"
else
  echo "ERROR: python3 (3.10+) not found in PATH. Please install Python 3.10+ first." >&2
  exit 2
fi

if ! "$PY_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'; then
  echo "ERROR: Python 3.10+ is required (found: $("$PY_BIN" --version 2>&1))." >&2
  exit 2
fi

# Pre-validate required source files before touching any user directory
for req in \
  "$RULE_TEMPLATE" \
  "$HOOKS_SRC/anti_drift_hook_agy.py" \
  "$HOOKS_SRC/self_protect_hook.py" \
  "$HOOKS_SRC/stop_verify_gate.py" \
  "$HOOKS_SRC/dual_guard_evolve.py" \
  "$HOOKS_SRC/audit_ai_bypasses.py"; do
  if [ ! -f "$req" ]; then
    echo "ERROR: Required source file missing: $req" >&2
    exit 2
  fi
done

RUN_TAG="$("$PY_BIN" -c 'import datetime, uuid; print(datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6])')"

backup_unique() {
  local target="$1"
  if [ -f "$target" ]; then
    local bak="${target}.bak-${RUN_TAG}"
    cp -p "$target" "$bak"
    echo "  [Backup] $bak"
  fi
}

merge_global_rule() {
  local target_file="$1"
  "$PY_BIN" -X utf8 - "$target_file" "$RULE_TEMPLATE" "$RUN_TAG" <<'PYEOF'
import os, shutil, sys, tempfile
from pathlib import Path

raw_target = Path(sys.argv[1])
target = raw_target.resolve() if raw_target.is_symlink() else raw_target
tpl = Path(sys.argv[2])
run_tag = sys.argv[3]
marker = "## 4. 社区最新高星铁律与 Prompt/Skill 深度跨构查杀"

tpl_text = tpl.read_text(encoding="utf-8")
target.parent.mkdir(parents=True, exist_ok=True)

if not target.is_file():
    target.write_text(tpl_text, encoding="utf-8", newline="\n")
    print(f"  [Created rules] {raw_target}")
    raise SystemExit(0)

try:
    existing = target.read_text(encoding="utf-8-sig")
except UnicodeDecodeError:
    print(f"  [Skipped] {raw_target} is not valid UTF-8; left untouched.", file=sys.stderr)
    raise SystemExit(0)

if marker in existing:
    print(f"  [Skipped] {raw_target} already contains this ruleset")
    raise SystemExit(0)

bak = Path(f"{target}.bak-{run_tag}")
shutil.copy2(target, bak)
print(f"  [Backup] {bak}")

merged = existing.rstrip() + "\n\n---\n\n" + tpl_text.lstrip()
fd, tmp_name = tempfile.mkstemp(dir=str(target.parent), suffix=".tmp")
try:
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(merged)
    os.replace(tmp_name, target)
finally:
    if os.path.exists(tmp_name):
        os.unlink(tmp_name)
print(f"  [Appended rules] {raw_target} (all existing content preserved)")
PYEOF
}

# 1. Antigravity
AGY_CFG="$HOME_DIR/.gemini/config"
if [ -d "$AGY_CFG" ]; then
  echo ""
  echo "[1/3] Detected Antigravity ($AGY_CFG)"
  AGY_KIT_DIR="$AGY_CFG/hooks/guardrails-kit"

  if [ "$APPEND_RULES_ONLY" -eq 0 ]; then
    HOOKS_JSON="$AGY_CFG/hooks.json"
    # Pre-validate existing hooks.json before copying any hook files
    if [ -f "$HOOKS_JSON" ]; then
      if ! "$PY_BIN" -X utf8 -c 'import json, sys; d = json.loads(open(sys.argv[1], encoding="utf-8-sig").read()); assert isinstance(d, dict)' "$HOOKS_JSON"; then
        echo "ERROR: Existing $HOOKS_JSON is not a valid JSON object; aborted without modifying files." >&2
        exit 2
      fi
    fi

    mkdir -p "$AGY_KIT_DIR"
    backup_unique "$HOOKS_JSON"

    cp "$HOOKS_SRC/anti_drift_hook_agy.py" "$AGY_KIT_DIR/anti_drift_hook.py"
    cp "$HOOKS_SRC/self_protect_hook.py" "$AGY_KIT_DIR/self_protect_hook.py"
    cp "$HOOKS_SRC/stop_verify_gate.py" "$AGY_KIT_DIR/stop_verify_gate.py"
    cp "$HOOKS_SRC/dual_guard_evolve.py" "$AGY_KIT_DIR/dual_guard_evolve.py"
    cp "$HOOKS_SRC/audit_ai_bypasses.py" "$AGY_KIT_DIR/audit_ai_bypasses.py"
    if [ -f "$SCRIPTS_SRC/blind-review.py" ]; then
      cp "$SCRIPTS_SRC/blind-review.py" "$AGY_KIT_DIR/blind-review.py"
    fi
    chmod +x "$AGY_KIT_DIR"/*.py

    RULES_DST="$AGY_KIT_DIR/dual_guard_rules.json"
    if [ ! -f "$RULES_DST" ]; then
      cp "$HOOKS_SRC/dual_guard_rules.json" "$RULES_DST"
    else
      echo "  [Preserved] Existing personal dual_guard_rules.json kept intact"
    fi

    "$PY_BIN" -X utf8 - "$HOOKS_JSON" "$PY_BIN" \
      "$AGY_KIT_DIR/anti_drift_hook.py" \
      "$AGY_KIT_DIR/self_protect_hook.py" \
      "$AGY_KIT_DIR/stop_verify_gate.py" <<'PYEOF'
import json, os, sys, tempfile
from pathlib import Path

raw_hooks = Path(sys.argv[1])
hooks_path = raw_hooks.resolve() if raw_hooks.is_symlink() else raw_hooks
py_bin = sys.argv[2]
anti_path = sys.argv[3]
prot_path = sys.argv[4]
stop_path = sys.argv[5]
key = "agent-guardrails-kit"

if hooks_path.is_file():
    data = json.loads(hooks_path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("hooks.json root must be a JSON object")
else:
    data = {}

data[key] = {
    "enabled": True,
    "PreInvocation": [
        {"type": "command", "command": f'"{py_bin}" -X utf8 "{anti_path}"', "timeout": 5}
    ],
    "PreToolUse": [
        {
            "matcher": "*",
            "hooks": [
                {"type": "command", "command": f'"{py_bin}" -X utf8 "{prot_path}"', "timeout": 5}
            ]
        }
    ],
    "Stop": [
        {"type": "command", "command": f'"{py_bin}" -X utf8 "{stop_path}"', "timeout": 12}
    ]
}

hooks_path.parent.mkdir(parents=True, exist_ok=True)
fd, tmp_name = tempfile.mkstemp(dir=str(hooks_path.parent), suffix=".tmp")
try:
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp_name, hooks_path)
finally:
    if os.path.exists(tmp_name):
        os.unlink(tmp_name)
PYEOF
    echo "  [Enabled hooks] $HOOKS_JSON (key: agent-guardrails-kit)"
  fi

  merge_global_rule "$AGY_CFG/AGENTS.md"
else
  echo ""
  echo "[1/3] Antigravity not detected (~/.gemini/config), skipped"
fi

# 2. Codex
CODEX_DIR="$HOME_DIR/.codex"
if [ -d "$CODEX_DIR" ]; then
  echo ""
  echo "[2/3] Detected Codex ($CODEX_DIR)"
  CODEX_KIT_DIR="$CODEX_DIR/hooks/guardrails-kit"
  mkdir -p "$CODEX_KIT_DIR"

  if [ "$APPEND_RULES_ONLY" -eq 0 ]; then
    cp "$HOOKS_SRC/anti_drift_hook_codex.py" "$CODEX_KIT_DIR/anti_drift_hook.py"
    cp "$HOOKS_SRC/dual_guard_evolve.py" "$CODEX_KIT_DIR/dual_guard_evolve.py"
    chmod +x "$CODEX_KIT_DIR"/*.py
    if [ ! -f "$CODEX_KIT_DIR/dual_guard_rules.json" ]; then
      cp "$HOOKS_SRC/dual_guard_rules.json" "$CODEX_KIT_DIR/dual_guard_rules.json"
    fi
    echo "  [Installed Codex hooks] $CODEX_KIT_DIR (manual step: wire UserPromptSubmit to anti_drift_hook.py)"
  fi
  merge_global_rule "$CODEX_DIR/AGENTS.md"
else
  echo ""
  echo "[2/3] Codex not detected (~/.codex), skipped"
fi

# 3. Claude Code
CLAUDE_DIR="$HOME_DIR/.claude"
if [ -d "$CLAUDE_DIR" ]; then
  echo ""
  echo "[3/3] Detected Claude Code ($CLAUDE_DIR)"
  merge_global_rule "$CLAUDE_DIR/CLAUDE.md"
else
  echo ""
  echo "[3/3] Claude Code not detected (~/.claude), skipped"
fi

# 4. Global clean-handoff skill
CLEAN_SKILL_SRC="$SKILLS_SRC/clean-handoff/SKILL.md"
if [ "$APPEND_RULES_ONLY" -eq 0 ] && [ -f "$CLEAN_SKILL_SRC" ]; then
  CLEAN_SKILL_DIR="$HOME_DIR/.agents/skills/clean-handoff"
  CLEAN_SKILL_DST="$CLEAN_SKILL_DIR/SKILL.md"
  mkdir -p "$CLEAN_SKILL_DIR"
  backup_unique "$CLEAN_SKILL_DST"
  cp "$CLEAN_SKILL_SRC" "$CLEAN_SKILL_DST"
  echo ""
  echo "[Skill] Installed clean-handoff -> $CLEAN_SKILL_DST"
fi

echo ""
echo "Installation summary:"
echo "  - Antigravity: PreInvocation / PreToolUse / Stop hooks registered + rules merged (restart client to activate)."
echo "  - Codex: hook scripts copied + rules merged (manually wire UserPromptSubmit -> anti_drift_hook.py in Codex settings)."
echo "  - Claude Code: global rules appended to CLAUDE.md."
