# Agent Guardrails Kit

[![Cross-Platform CI](https://img.shields.io/badge/CI-Windows%20%7C%20macOS%20%7C%20Linux-brightgreen)](.github/workflows/ci.yml)
[![Zero Dependencies](https://img.shields.io/badge/core%20hooks-Python%203.10%2B%20stdlib%20only-blue)](#quick-install)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

English | [简体中文](README_ZH.md)

**Prompts suggest. Hooks enforce.**  
Deterministic code-level guardrails, anti-sycophancy sentinels, and isolated cross-model blind review for **Antigravity**, **Codex**, and **Claude Code**.

![Agent Guardrails Kit Hero](docs/images/hero-en.png)

---

## Quick Install

**Prerequisite:** Python 3.10+ in `PATH` (core hooks use the Python standard library only—zero third-party `pip` packages).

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

> **Non-destructive guarantee:** Pre-validates Python 3.10+ and existing `hooks.json`, creates timestamped `.bak-*` backups before any write, resolves symlinks safely (dotfiles-friendly), and never overwrites your existing hooks or personal `dual_guard_rules.json`.  
> **Uninstall:** `.\uninstall.ps1` (Windows) or `./uninstall.sh` (macOS / Linux).

---

## Why This Exists

I built this kit while running a solo AI short-film production pipeline. Over long multi-turn sessions, system prompts alone kept failing in three predictable ways:
- **Instant flip-flopping** — apologizing and reversing an answer on a simple *"are you sure?"* without checking facts.
- **Laziness & false "fixed" claims** — retrying blindly instead of checking up-to-date docs, skipping templates, finishing with broken syntax, or hallucinating local `file:///` paths.
- **Silent regressions & rule tampering** — breaking earlier constraints across edits, looping in stale patches, or attempting to edit guardrail rules / run `rm -rf` / `--no-verify`.

Prompts are probabilistic—models forget them in long contexts. **Code-level hooks are deterministic.**

---

## Two-Part Collaborative Architecture (12 Built-in Safeguards)

![Two-Part Collaborative Architecture](docs/images/architecture-en.png)

### Part 1 · Thinking & Delegation (0 Noise on Casual Chat)
1. **Research & Root-Cause Sentinel (`PreInvocation` — `anti_drift_hook` + `GLOBAL_RULES.md`)**
   - Silent on casual conversation (zero extra tokens); triggers only on high-risk patterns:
   - **Anti-Flip-Flop:** requires fact-checking before reversing on unsupported pushback.
   - **Essence-First & Anti-Drift:** asks one key clarifying question at a time and locks established constraints during multi-turn edits.
   - **Auto-Research on Stuck / Selection:** halts blind retry loops and stale-memory guesses; enforces checking recent (30–60 day) official docs & community pitfalls.
   - **Template & Review Guard:** enforces reading templates before drafting prompts/skills, giving a brief plain-language heads-up before edits, and running cross-model review before saving.
2. **On-Demand Clean Handoff & Model Tier Guidance (`clean-handoff` skill + `MODEL_TIER_GUARD`)**
   - **Fresh Subagent Only When Needed:** once discussion converges—or after 2+ circular revision rounds—strips failed drafts into a 4-field brief and dispatches a clean subagent after your confirmation.
   - **Model-Agnostic Tier Alerts:** detects model/reasoning tiers (customizable via `AI_MODEL_TIER_MAP`), nudging you to step up for heavy architecture/audits and back down for lightweight tasks.

### Part 2 · Hard Gates & Verification (Deterministic Middleware)
3. **Physical Self-Protection & Destructive Brake (`PreToolUse` — `self_protect_hook.py`)**
   - Blocks edits or shell mutations targeting guardrail hooks, `hooks.json`, `AGENTS.md`, `CLAUDE.md`, or `.claude/settings.json` unless explicitly authorized in the current turn.
   - Allows clean read-only inspection (`ls`, `fd`, `rg`) while blocking chained/redirect/interpreter bypasses (`&&`, `;`, `>`, `python -c`, etc.).
   - Hard-brakes irreversible commands (`rm -rf`, `git reset --hard`, `git push --force`, `git commit --no-verify`) unless explicitly authorized in the current turn (extendable via `AI_HIGH_COST_CMD_RE`).
4. **Deterministic Exit Verification Gate (`Stop` — `stop_verify_gate.py`)**
   - Automatically syntax-checks edited `.py`, `.json`, `.ps1`, and `.sh` files and verifies local `file:///` links exist on disk (Windows & Unix paths), with a built-in loop fuse.
5. **Isolated Cross-Model Blind Reviewer & Local Evolution (`blind-review.py`, `dual_guard_evolve.py`, `audit_ai_bypasses.py`)**
   - Runs a second model CLI (`codex`, `claude`, `gemini`, `kimi`) in an empty temp directory to strip chat bias and catch real P0/P1 flaws.
   - Learns your personal correction habits locally and audits the last 24h for shortcut signals.

![Cross-Model Blind Peer Review](docs/images/blind-review-en.png)

---

## Client Support Matrix

| Client | Configured by Installer | Active Safeguards & Remaining Step |
| :--- | :--- | :--- |
| **Antigravity** | Installs all hooks + `blind-review.py` + registers `PreInvocation` / `PreToolUse` / `Stop` in `hooks.json` + appends global rules + installs `clean-handoff` skill | **Full suite auto-wired** (all 3 hook gates + rules + skill) — restart client to activate. |
| **Codex** | Installs hook scripts to `~/.codex/hooks/guardrails-kit/` + appends global rules to `AGENTS.md` | **Rules active immediately; 1-step hook wire:** point `UserPromptSubmit` to `anti_drift_hook.py` in Codex settings (`self_protect_hook.py` & `stop_verify_gate.py` are also copied locally for optional wiring). |
| **Claude Code** | Appends global rules to `~/.claude/CLAUDE.md` | **Rules active immediately; optional hook wire:** wire `self_protect_hook.py` & `stop_verify_gate.py` into `settings.json` (both auto-detect Claude Code's native JSON protocol). |

---

## Running Tests

```bash
python3 -X utf8 -m unittest discover -s tests -p "test_*.py" -v
```

The 18-test cross-platform suite runs automatically on **Windows, macOS, and Linux** via [GitHub Actions](.github/workflows/ci.yml) (17 active tests per OS, skipping the 1 OS-specific installer test).

---

## Privacy, Scope & License

- **Core Hooks — Local & Zero Telemetry:** All guardrail hooks and local audit scripts run locally on your machine using Python 3.10+ stdlib only, making zero network calls and recording structured audit signals rather than raw conversation dumps.
- **Blind Review CLI Scope:** `scripts/blind-review.py` is an optional wrapper that invokes whichever reviewer CLI you choose (`codex`, `claude`, `gemini`, or `kimi`) and follows that CLI's own authentication and network policy.
- Licensed under the [MIT License](LICENSE). Issues and PRs are welcome!
