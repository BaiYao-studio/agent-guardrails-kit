# Agent Guardrails Kit

[![Cross-Platform CI](https://img.shields.io/badge/CI-Windows%20%7C%20macOS%20%7C%20Linux-brightgreen)](.github/workflows/ci.yml)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-Python%203.10%2B%20stdlib%20only-blue)](#installation)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

English | [简体中文](README_ZH.md)

**Deterministic code-level guardrails, anti-sycophancy hooks, and blind cross-model peer review for AI coding agents (Antigravity, Codex, Claude Code).**

Zero third-party dependencies. Runs locally on **Windows, macOS, and Linux** using only the Python 3.10+ standard library.

---

## Why I Built This

I built this kit while producing a solo AI short-film pipeline. Over long multi-turn sessions, LLMs kept falling into the same frustrating failure modes:
- **Sycophancy & flip-flopping** — immediately apologizing and changing their answer whenever pushed back without new evidence.
- **Silent regressions** — fixing the latest request while quietly breaking earlier constraints.
- **Fake "Done"** — claiming a script or config is fixed without running a syntax check, or hallucinating file paths that don't exist on disk.
- **Guardrail tampering** — attempting to weaken or edit rules/hooks when blocked.

Prompts alone are probabilistic—models forget them in long contexts. **Hooks are deterministic.** This kit wraps your agent in lightweight, code-level middleware that only fires when needed.

---

## Core Capabilities

1. **Zero-Noise Context Sentinel (`PreInvocation` — `anti_drift_hook`)**
   - Silent on casual chat (0 token overhead).
   - Fires targeted reminders only on 7 real failure triggers: root-cause evasion, multi-turn drift/regressions, unreviewed prompt/skill edits, stuck retry loops, stale memory claims, 2-round revision deadlocks (triggers `clean-handoff` skill), and unsupported pushback flip-flopping.
2. **Physical Self-Protection & Destructive Brake (`PreToolUse` — `self_protect_hook.py`)**
   - Blocks unauthorized edits or shell mutations targeting your guardrail hooks, `hooks.json`, `AGENTS.md`, `CLAUDE.md`, or `.claude/settings.json`.
   - Allows clean read-only inspection (`ls`, `fd`, `rg`) while blocking chained/redirect/dynamic-interpreter bypasses (`&&`, `;`, `>`, `python -c`, etc.).
   - Hard-brakes irreversible commands (`rm -rf`, `git reset --hard`, `git push --force`, `git commit --no-verify`) unless explicitly authorized in the current turn.
3. **Deterministic Exit Verification Gate (`Stop` — `stop_verify_gate.py`)**
   - Automatically syntax-checks edited `.py`, `.json`, `.ps1`, and `.sh` files before the agent can claim completion.
   - Detects hallucinated `file:///` links that do not exist on disk (Windows & Unix paths).
   - Built-in loop fuse prevents infinite retry cycles.
4. **Neutral Cross-Model Blind Reviewer (`scripts/blind-review.py`)**
   - Runs Codex / Claude / Gemini / Kimi in an isolated temporary directory with randomized delimiters to strip chat bias and surface real P0/P1 flaws.
5. **Local Habit Learning & 24h Read-Only Audit (`dual_guard_evolve.py` & `audit_ai_bypasses.py`)**
   - Learns your personal correction phrasing locally (strips paths/names, zero cloud upload).
   - Scans the last 24h of sessions for shortcut/complaint signals without logging private conversation text.

---

## Client Support Matrix

| Client | What the Installer Configures | Notes |
| :--- | :--- | :--- |
| **Antigravity** | Installs all hooks + `blind-review.py` + registers `PreInvocation` / `PreToolUse` / `Stop` in `hooks.json` + appends global rules + installs `clean-handoff` skill | Restart client to activate. |
| **Codex** | Installs hook scripts to `~/.codex/hooks/guardrails-kit/` + appends global rules to `AGENTS.md` | Wire `UserPromptSubmit` to `anti_drift_hook.py` in Codex settings. |
| **Claude Code** | Appends global rules to `~/.claude/CLAUDE.md` | `self_protect_hook.py` & `stop_verify_gate.py` also auto-detect Claude Code's native JSON protocol if wired into `settings.json`. |

---

## Installation

**Prerequisite:** Python 3.10+ in `PATH`.

### Windows (PowerShell)
```powershell
git clone https://github.com/BaiYao-studio/agent-guardrails-kit.git
cd agent-guardrails-kit
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

### macOS / Linux (Bash)
```bash
git clone https://github.com/BaiYao-studio/agent-guardrails-kit.git
cd agent-guardrails-kit
chmod +x install.sh uninstall.sh
./install.sh
```

> **Safety guarantees:** The installer pre-validates Python 3.10+ and existing `hooks.json` before modifying anything, creates timestamped `.bak-*` backups, resolves symlinks safely (dotfiles-friendly), and never overwrites your existing hooks or personal `dual_guard_rules.json`.

### Uninstall
- **Windows:** `powershell -NoProfile -ExecutionPolicy Bypass -File .\uninstall.ps1`
- **macOS / Linux:** `./uninstall.sh`

---

## Running Tests

```bash
python3 -X utf8 -m unittest discover -s tests -p "test_*.py" -v
```

Tests run automatically on **Windows, macOS, and Linux** via [GitHub Actions](.github/workflows/ci.yml).

---

## Privacy & License

- **100% Local & Read-Only Telemetry:** No network calls, no analytics, no private paths or conversation text ever written to reports.
- Licensed under the [MIT License](LICENSE).
