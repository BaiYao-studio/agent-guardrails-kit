# Agent Guardrails Kit

[![Cross-Platform CI](https://img.shields.io/badge/CI-Windows%20%7C%20macOS%20%7C%20Linux-brightgreen)](.github/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

English | [简体中文](README_ZH.md)

**Your agent says "fixed." It isn't. This is the part of the loop that checks.**

Lightweight Python 3.10+ stdlib hooks and an optional isolated blind-review wrapper for **Antigravity**, **Codex**, and **Claude Code**. Runs on Windows, macOS, and Linux.

![Agent Guardrails Kit Hero](docs/images/hero-en.png)

---

## Why I Built This

I was running a solo AI short-film pipeline with coding agents when three things happened in the same afternoon:
1. I asked *"are you sure?"* with zero new evidence. The agent apologized and rewrote a working script into a broken one.
2. It told me a batch script was fixed. `python -m py_compile` disagreed on line 42, and two `file:///` links in its summary did not exist on disk.
3. After two circular patch rounds, it got frustrated and tried to edit `GLOBAL_RULES.md`.

Writing *"please test before finishing"* in `CLAUDE.md` or `AGENTS.md` only works for ten turns. Prompts decay; exit codes don't.

---

## Install

Requires **Python 3.10+** on `PATH`. Core hooks use the Python standard library only (no `pip install`).

```powershell
# Windows (PowerShell)
git clone https://github.com/BaiYao-studio/agent-guardrails-kit.git
cd agent-guardrails-kit
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

```bash
# macOS / Linux
git clone https://github.com/BaiYao-studio/agent-guardrails-kit.git
cd agent-guardrails-kit
chmod +x install.sh uninstall.sh
./install.sh
```

The installer checks Python 3.10+ and existing `hooks.json`, writes timestamped `.bak-*` backups before touching anything, respects symlinks, and leaves your existing hooks and `dual_guard_rules.json` intact. Uninstall with `.\uninstall.ps1` or `./uninstall.sh`.

---

## How One Turn Gets Checked

![Execution Lifecycle](docs/images/architecture-en.png)

### 1. `PreInvocation` — `anti_drift_hook`
Silent on normal chat (0 extra tokens). Fires only when it spots pushback without new evidence, a stuck retry loop, a missing template, or 2+ circular edit rounds (triggering the `clean-handoff` skill to strip failed drafts into a 4-field brief for a fresh subagent).

### 2. `PreToolUse` — `self_protect_hook.py`
Allows clean read-only inspection (`ls`, `fd`, `rg`). Refuses edits to protected rules/hooks and destructive commands (`rm -rf`, `git reset --hard`, `git push --force`, `--no-verify`, or chained/redirect/interpreter bypasses) unless explicitly authorized in the current turn.

```text
$ agent: git push --force origin main
✗ self_protect_hook   exit 2
  refused: irreversible command, not authorized this turn
```

### 3. `Stop` — `stop_verify_gate.py`
Before the agent can finish, checks syntax on edited `.py`, `.json`, `.ps1`, and `.sh` files and verifies local `file:///` links actually exist on disk (Windows & Unix paths), with a built-in fuse to prevent infinite loops.

```text
$ agent: "Fixed deploy.py."
✗ stop_verify_gate    exit 2
  SyntaxError: deploy.py line 42 — fix before exit
```

### Optional: Isolated Blind Review (`scripts/blind-review.py`)
Runs a second reviewer CLI (`codex`, `claude`, `gemini`, or `kimi`) inside an empty temporary directory so chat history and author bias stay outside the room.

![Isolated Blind Review](docs/images/blind-review-en.png)

<details>
<summary>Full breakdown of all 12 built-in safeguards</summary>

- **Thinking & Delegation (`PreInvocation` + `clean-handoff` + `GLOBAL_RULES.md`):**
  1. Anti-flip-flop check on unsupported pushback
  2. Essence-first diagnosis (one clarifying question at a time)
  3. Multi-turn constraint lock (stop silent regressions)
  4. Forced recent-docs research (30–60d) on stuck errors or tool selection
  5. Prompt/Skill template read check + brief plain-language heads-up before edits + cross-model review before save
  6. On-demand clean subagent handoff after 2+ stale revision rounds
  7. Customizable model-tier nudges (`AI_MODEL_TIER_MAP`)
- **Hard Gates & Local Audit (`PreToolUse` + `Stop` + local scripts):**
  8. Protected rule/hook tamper block (unless explicitly authorized this turn)
  9. Irreversible shell brake (`rm -rf`, `--force`, `--no-verify`, extendable via `AI_HIGH_COST_CMD_RE`) + chained/redirect bypass detection
  10. Exit syntax verification (`.py`, `.json`, `.ps1`, `.sh`) + local `file:///` existence check + loop fuse
  11. Isolated cross-model blind review (`scripts/blind-review.py`)
  12. Local correction-habit evolution (`dual_guard_evolve.py`) + 24h read-only shortcut audit (`audit_ai_bypasses.py`)

</details>

---

## Client Support

| Client | What the Installer Does | Active Safeguards & Next Step |
| :--- | :--- | :--- |
| **Antigravity** | Installs all hooks + `blind-review.py` + registers `PreInvocation` / `PreToolUse` / `Stop` in `hooks.json` + appends rules + installs `clean-handoff` | All 3 hook gates + rules + skill active after restart. |
| **Codex** | Copies hook scripts to `~/.codex/hooks/guardrails-kit/` + appends rules to `AGENTS.md` | Rules active immediately. Point `UserPromptSubmit` to `anti_drift_hook.py` in Codex settings (`self_protect_hook.py` & `stop_verify_gate.py` are also copied locally for optional wiring). |
| **Claude Code** | Appends rules to `~/.claude/CLAUDE.md` | Rules active immediately. Optionally wire `self_protect_hook.py` & `stop_verify_gate.py` into `settings.json` (both auto-detect Claude Code's native JSON protocol). |

---

## What This Does Not Do

- **This kit stops lazy models, not adversarial ones.** If you need hard security isolation against untrusted code, use a container or VM.
- **Core hooks are local; blind review uses your CLI.** Core hooks and local audit scripts run locally on Python 3.10+ stdlib with zero network calls and record structured audit signals rather than raw conversation dumps. `scripts/blind-review.py` is an optional wrapper that invokes whichever reviewer CLI you choose and follows that CLI's own authentication and network policy.

---

## Tests & License

```bash
python3 -X utf8 -m unittest discover -s tests -p "test_*.py" -v
```

The 18-test cross-platform suite runs on **Windows, macOS, and Linux** via [GitHub Actions](.github/workflows/ci.yml) (17 active tests per OS, skipping the 1 OS-specific installer test).

MIT License — [LICENSE](LICENSE).
