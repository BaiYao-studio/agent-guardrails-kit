# Agent Guardrails Kit（AI 防偷懒钩子套件）

[![Cross-Platform CI](https://img.shields.io/badge/CI-Windows%20%7C%20macOS%20%7C%20Linux-brightgreen)](.github/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

[English](README.md) | 简体中文

**你的 AI 嘴上喊着“已修好”，其实报错红成一片。这套钩子就是负责把它拦下来查的那一段代码。**

核心仅用 Python 3.10+ 标准库，跨 Windows / macOS / Linux，适配 **Antigravity**、**Codex** 与 **Claude Code**，另附一个可选的空目录跨模型盲审脚本。

![Agent Guardrails Kit 概览](docs/images/hero-zh.png)

---

## 为什么写这个

一个人搭 AI 短片流水线时，同一个下午撞上三件事：
1. 我随口反问一句“你确定吗”，没给任何新证据，AI 当场道歉，把原本对的脚本改成了错的；
2. 它自信宣布批处理脚本已经修完，一跑 `py_compile` 第 42 行直接语法报错，总结里还编了两个硬盘上根本不存在的 `file:///` 路径；
3. 连改两轮改僵后，它卡壳急了，顺手就要去改我的 `GLOBAL_RULES.md`。

在 `CLAUDE.md` 或 `AGENTS.md` 里叮嘱“先测试再交差”顶多管十轮。长对话里提示词会失效，但 `exit 2` 不会。

---

## 安装

前提：电脑已安装 **Python 3.10+** 且已加入 `PATH`（核心钩子零第三方依赖，不用 `pip install`）。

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

安装前会先校验 Python 版本与现有 `hooks.json`，改动前自动生成 `.bak-*` 备份，兼容软链接，不覆盖你原有的其他钩子和 `dual_guard_rules.json`。卸载运行 `.\uninstall.ps1` 或 `./uninstall.sh`。

---

## 一轮对话里，三个拦人的地方

![单轮对话生命周期](docs/images/architecture-zh.png)

### 1. `PreInvocation` — `anti_drift_hook`
日常闲聊静默放行，不烧额外 Token。只在踩中高频翻车信号时唤醒：无新证据反问秒滑跪、报错闭门瞎试不查新资料、写提示词跳过模板，或者连改两轮改僵（触发 `clean-handoff` 技能，把废稿压成 4 格交接包，经你确认再派干净子代理重开）。

### 2. `PreToolUse` — `self_protect_hook.py`
放行干净的只读查看（`ls`、`fd`、`rg`）。未经本轮明确授权，直接拦死修改规则/钩子文件，以及 `rm -rf`、`git reset --hard`、`git push --force`、`--no-verify` 和 `&&`/重定向/`python -c` 拼接绕过。

```text
$ agent: git push --force origin main
✗ self_protect_hook   exit 2
  已拦截：不可逆高危操作，未经本轮明确授权
```

### 3. `Stop` — `stop_verify_gate.py`
交差前自动验本轮改过的 `.py`、`.json`、`.ps1`、`.sh` 语法，并核对回复里的本地 `file:///` 路径是不是真在硬盘上（兼容 Win/Mac/Linux），自带熔断防止死循环。

```text
$ agent: "已修复 deploy.py，全部搞定。"
✗ stop_verify_gate    exit 2
  SyntaxError: deploy.py 第 42 行语法报错 — 退回重写
```

### 可选：空目录跨模型盲审（`scripts/blind-review.py`）
开一个空临时目录调用你选的第二个模型 CLI（`codex` / `claude` / `gemini` / `kimi`），把原对话里的讨好惯性和历史包袱全挡在门外，只看目标文件抓 P0/P1 真硬伤。

![空目录跨模型盲审](docs/images/blind-review-zh.png)

<details>
<summary>展开查看全部 12 项实装能力</summary>

- **思考与派活（`PreInvocation` + `clean-handoff` + `GLOBAL_RULES.md`）**
  1. 无新证据反问防滑跪
  2. 先挖本质，缺信息一次只问一题
  3. 多轮修改锁定既有前提，防改新坏旧
  4. 报错卡壳或技术选型强制查近 30–60 天最新资料
  5. 写提示词/Skill 必读模板 + 改前白话报备 + 落盘前送审
  6. 连改 2 轮改僵触发清场派干净子代理
  7. 自定义模型档位升降提醒（`AI_MODEL_TIER_MAP`）
- **硬门禁与本地巡检（`PreToolUse` + `Stop` + 本地脚本）**
  8. 拦截未授权修改护栏与规则文件
  9. 拦截 `rm -rf` / 强推 / `--no-verify`（支持 `AI_HIGH_COST_CMD_RE` 扩展）与命令拼接绕过
  10. 出门语法校验（`.py`/`.json`/`.ps1`/`.sh`）+ 本地 `file:///` 路径核验 + 死循环熔断
  11. 空目录跨模型盲审脚本（`scripts/blind-review.py`）
  12. 本地纠偏口癖自进化（`dual_guard_evolve.py`）+ 24 小时只读偷懒巡检（`audit_ai_bypasses.py`）

</details>

---

## 三端支持情况

| 客户端 | 安装器自动做的事 | 生效范围与剩余步骤 |
| :--- | :--- | :--- |
| **Antigravity** | 安装全套钩子 + `blind-review.py` + 注册 `PreInvocation` / `PreToolUse` / `Stop` 至 `hooks.json` + 追加规则 + 安装 `clean-handoff` | 三道钩子、规则与技能全部自动挂好，重启客户端生效。 |
| **Codex** | 拷入钩子至 `~/.codex/hooks/guardrails-kit/` + 追加规则至 `AGENTS.md` | 规则立即生效；在 Codex 设置里把 `UserPromptSubmit` 指向 `anti_drift_hook.py` 即可（`self_protect_hook.py` 与 `stop_verify_gate.py` 已一并拷入供按需挂载）。 |
| **Claude Code** | 追加规则至 `~/.claude/CLAUDE.md` | 规则立即生效；按需在 `settings.json` 接入 `self_protect_hook.py` 与 `stop_verify_gate.py`（均原生自动识别 Claude Code JSON 协议）。 |

---

## 这套工具不干什么

- **只防偷懒的模型，不防恶意模型。** 如果你要跑不可信代码做安全隔离，请用容器或虚拟机。
- **核心钩子纯本地，盲审走你选的 CLI。** 核心钩子和本地巡检只用 Python 3.10+ 标准库在本地运行，零联网请求，巡检只记结构化信号计数、不转储对话原文；`scripts/blind-review.py` 是可选封装，按你指定的审稿 CLI 走该 CLI 自身的认证与联网策略。

---

## 测试与协议

```bash
python3 -X utf8 -m unittest discover -s tests -p "test_*.py" -v
```

共 18 项跨平台单元测试，通过 [GitHub Actions](.github/workflows/ci.yml) 在 **Windows、macOS、Linux** 三系统自动实跑（每系统实跑 17 项，自动跳过 1 项异构系统专属安装测试）。

基于 [MIT License](LICENSE) 开源。
