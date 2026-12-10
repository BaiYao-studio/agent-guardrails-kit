# Agent Guardrails Kit

[![Cross-Platform CI](https://img.shields.io/badge/CI-Windows%20%7C%20macOS%20%7C%20Linux-brightgreen)](.github/workflows/ci.yml)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-Python%203.10%2B%20stdlib%20only-blue)](#installation)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

English | [简体中文](README_ZH.md)

**Deterministic code-level guardrails, anti-sycophancy hooks, and blind cross-model peer review for AI coding agents (Antigravity, Codex, Claude Code).**

Zero third-party dependencies. Runs locally on **Windows, macOS, and Linux** using only the Python 3.10+ standard library.

![Before vs After](docs/images/before-after.png)

---

## Why I Built This

I built this kit while producing a solo AI video pipeline. Over long multi-turn sessions, LLMs kept falling into three frustrating failure modes:
- **Instant sycophancy & flip-flopping** — immediately apologizing and changing their answer whenever pushed back without new evidence.
- **Laziness & guessing** — retrying blindly when stuck instead of researching up-to-date docs/GitHub issues, skipping templates, claiming "fixed" with broken syntax, or hallucinating local file paths.
- **Destructive drift & tampering** — silently overwriting earlier constraints, getting stuck in circular patch loops, or trying to edit rules/hooks or run `--no-verify` / `rm -rf`.

Prompts alone are probabilistic—models forget them in long contexts. **Hooks are deterministic.**

![Architecture](docs/images/architecture.png)

---

## Core Capabilities (12 Built-In Safeguards)

1. **Zero-Noise Context Sentinel (`PreInvocation` — `anti_drift_hook`, 8 targeted triggers)**
   - Silent on casual chat (0 token overhead).
   - Fires only when triggered:
     - **Anti-Flip-Flop**: blocks blind apologies on unsupported pushback; forces fact-checking first.
     - **Essence-First**: stops hand-waving A/B/C menus; enforces root-cause diagnosis and 1 clarifying question at a time.
     - **Anti-Drift**: locks established constraints during multi-turn revisions so new changes never break old invariants.
     - **Auto-Research on Stuck/Errors**: stops blind retry loops and enforces searching recent (30–60d) GitHub/official docs & issues.
     - **Community Research Guard**: blocks stale-memory recommendations for tools/plugins/models.
     - **Prompt/Skill Template & Review Guard**: enforces reading templates before drafting and cross-model review before saving.
     - **2-Round Clean Handoff (`clean-handoff` skill)**: when 2+ revision rounds go stale, strips polluted context into a 4-field brief and dispatches a fresh subagent (suggesting a model tier upgrade when needed).
     - **Smart Model Tier Alerts**: nudges you to switch up to High/`/boost` for heavy architecture/audits and back down to Medium for routine tasks.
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
