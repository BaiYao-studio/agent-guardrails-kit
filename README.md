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

## Two-Part Collaborative Architecture

### Part 1 · Thinking & Delegation System (Research + Root-Cause First → Fresh Subagent Only When Needed)
1. **Research & Root-Cause Sentinel (`PreInvocation` — `anti_drift_hook` + `GLOBAL_RULES.md`)**
   - Silent on casual chat (0 token overhead); fires only when needed:
   - **Anti-Flip-Flop**: blocks blind apologies on unsupported pushback; forces fact-checking first.
   - **Essence-First & Anti-Drift**: diagnoses root causes (1 clarifying question at a time) and locks established constraints across multi-turn edits.
   - **Auto-Research on Stuck/Selection**: stops blind retry loops and stale-memory guesses; enforces checking recent (30–60d) GitHub/official docs & pitfalls.
   - **Prompt/Skill Template & Review Guard**: enforces reading templates before drafting and cross-model review before saving.
2. **On-Demand Clean Handoff & Model Tier Guidance (`clean-handoff` skill + `MODEL_TIER_GUARD`)**
   - **Fresh Subagent When Needed**: once a messy discussion converges—or after 2+ stale revision rounds—strips failed drafts into a 4-field brief and dispatches a clean subagent after your confirmation (instead of blindly spawning subagents upfront).
   - **Model-Agnostic Tier Alerts**: detects model/reasoning tiers (customizable via `AI_MODEL_TIER_MAP`), nudging you to step up for heavy architecture/audits and back down for routine tasks.

### Part 2 · Hard Gates & Verification System (Deterministic Code Middleware)
3. **Physical Self-Protection & Destructive Brake (`PreToolUse` — `self_protect_hook.py`)**
   - Blocks unauthorized edits or shell mutations targeting guardrail hooks, `hooks.json`, `AGENTS.md`, `CLAUDE.md`, or `.claude/settings.json`.
   - Allows clean read-only inspection (`ls`, `fd`, `rg`) while blocking chained/redirect/dynamic-interpreter bypasses (`&&`, `;`, `>`, `python -c`, etc.).
   - Hard-brakes irreversible commands (`rm -rf`, `git reset --hard`, `git push --force`, `git commit --no-verify`) unless explicitly authorized.
4. **Deterministic Exit Verification Gate (`Stop` — `stop_verify_gate.py`)**
   - Automatically syntax-checks edited `.py`, `.json`, `.ps1`, and `.sh` files and verifies local `file:///` links actually exist on disk (Windows & Unix paths), with a built-in loop fuse.
5. **Neutral Cross-Model Blind Reviewer & Local Evolution (`blind-review.py`, `dual_guard_evolve.py`, `audit_ai_bypasses.py`)**
   - Runs Codex / Claude / Gemini / Kimi in an isolated temp dir to strip chat bias and surface real P0/P1 flaws.
   - Learns your personal correction habits locally and scans the last 24h for shortcut signals with zero privacy upload.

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
