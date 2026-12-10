# Agent Guardrails Kit（AI 防偷懒物理护栏套件）

[![Cross-Platform CI](https://img.shields.io/badge/CI-Windows%20%7C%20macOS%20%7C%20Linux-brightgreen)](.github/workflows/ci.yml)
[![Zero Dependencies](https://img.shields.io/badge/核心护栏-仅需%20Python%203.10%2B%20标准库-blue)](#快速安装)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

[English](README.md) | 简体中文

**提示词只是叮嘱，代码钩子才是底线。**  
一套跨 Windows / macOS / Linux、适配 **Antigravity / Codex / Claude Code** 的代码级 AI 防偷懒物理护栏与蒙眼跨模型盲审套件。

![Agent Guardrails Kit 概览](docs/images/hero-zh.png)

---

## 快速安装

**前提**：电脑已安装 Python 3.10+ 且已加入 `PATH`（核心护栏仅用 Python 标准库，零第三方 `pip` 依赖）。

### Windows（PowerShell）
```powershell
git clone https://github.com/BaiYao-studio/agent-guardrails-kit.git
cd agent-guardrails-kit
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

### macOS / Linux（Bash）
```bash
git clone https://github.com/BaiYao-studio/agent-guardrails-kit.git
cd agent-guardrails-kit
chmod +x install.sh uninstall.sh
./install.sh
```

> **安装安全保障**：安装前先校验 Python 3.10+ 与现有 `hooks.json`，修改前自动生成带时间戳的 `.bak-*` 备份，兼容软链接 dotfiles 管理，不覆盖你原有的其他钩子和个人 `dual_guard_rules.json`。  
> **卸载**：Windows 运行 `.\uninstall.ps1`，macOS / Linux 运行 `./uninstall.sh`。

---

## 为什么做这套东西？

这是我在一个人折腾 AI 短片制作流水线时，被 AI 逼出来的实战护栏。长对话用久了，光靠提示词里“嘴上叮嘱”根本管不住三大顽疾：
- **一问就顺从**：随口反问一句“你确定吗？”，它不查事实直接滑跪道歉改口，甚至顺着错误前提拍马屁；
- **爱偷懒瞎蒙**：遇报错闭门硬试不去查最新资料、写提示词不看模板、语法报错甚至编假路径仍自信喊“已修好”；
- **乱改文件改僵**：多轮修改顺手把前面定好的设定改丢、越改越僵，卡壳时还试图偷改你的规则文件或强推删库。

提示词是概率性的，对话一长模型照样忘；**把底线做成代码级钩子（Hooks），才是真管用的硬护栏。**

---

## 两套协同体系（12 项实装能力）

![两套协同护栏架构图](docs/images/architecture-zh.png)

### 第一套 · 思考与派活体系（平时闲聊 0 干扰，踩坑精准唤醒）
1. **先调研与剖析本质（`PreInvocation` · `anti_drift_hook` + `GLOBAL_RULES.md`）**
   - **防一问就顺从**：无新证据反问时，先查实据再答，禁止直接道歉滑跪；
   - **先挖本质 & 防改新坏旧**：缺信息一次只问一题，多轮纠偏强制锁住前面已成立的核心；
   - **遇报错/选型强制联网调研**：报错卡壳或聊插件/工具/模型时，禁闭门瞎试与背旧账，先查近 30–60 天社区与官方最新实测；
   - **写提示词/Skill 必读模板 + 跨构审查**：写词前先开模板、改前白话报备、落盘前送异构模型挑刺。
2. **按需清场派干净子代理 + 跨模型档位提醒（`clean-handoff` 技能 + `MODEL_TIER_GUARD`）**
   - **按需开干净子代理**：不是一上来乱开子代理，而是讨论收敛准备执行、或连改 2 轮改僵时，自动剥离废稿浓缩 4 格交接包、经你确认后再派干净子代理重来；
   - **跨模型档位智能升降提醒**：通用识别高中低档（支持按需通过 `AI_MODEL_TIER_MAP` 自定义模型映射），遇大架构提醒切更强模型/高思考档，转回轻量日常提醒切回轻量档省额度。

### 第二套 · 硬门禁与验收体系（代码级物理拦截 + 跨模型盲审）
3. **物理保险锁 & 乱改急刹（`PreToolUse` · `self_protect_hook.py`）**
   - 未经当轮明确授权，直接拦死改护栏/家规、`rm -rf`、强推、`--no-verify`；精准放行纯只读查看（`ls`/`fd`/`rg`），严防命令拼接与重定向绕过（高成本自定义脚本可通过 `AI_HIGH_COST_CMD_RE` 按需纳管）。
4. **出门硬验收门禁（`Stop` · `stop_verify_gate.py`）**
   - 交差前自动验 `.py`/`.json`/`.ps1`/`.sh` 语法，核查回复中本地 `file:///` 路径是否真实存在（兼容 Win/Mac/Linux），自带熔断防死循环。
5. **蒙眼跨模型盲审 & 本地自进化（`blind-review.py`、`dual_guard_evolve.py`、`audit_ai_bypasses.py`）**
   - 空目录隔离调用 Codex / Claude / Gemini / Kimi 零立场抓 P0/P1 真硬伤，输出结构化复核结论供你决定是否放行；
   - 本机悄悄学你的个人纠偏口癖 + 24h 只读偷懒巡检。

![跨模型蒙眼盲审实录](docs/images/blind-review-zh.png)

---

## 三端支持一览

| 客户端 | 安装器自动完成 | 默认生效范围与剩余步骤 |
| :--- | :--- | :--- |
| **Antigravity** | 安装全套钩子 + `blind-review.py` + 无损注册 `PreInvocation` / `PreToolUse` / `Stop` 至 `hooks.json` + 追加全局铁律 + 安装 `clean-handoff` 技能 | **全套自动挂载**（三道钩子 + 全局铁律 + 技能）— 重启客户端即刻生效 |
| **Codex** | 安装钩子脚本至 `~/.codex/hooks/guardrails-kit/` + 追加全局铁律至 `AGENTS.md` | **全局铁律立即生效；一步挂钩子**：在 Codex 设置中将 `UserPromptSubmit` 指向 `anti_drift_hook.py`（`self_protect_hook.py` 与 `stop_verify_gate.py` 已一并拷入本地供按需挂载） |
| **Claude Code** | 追加全局铁律至 `~/.claude/CLAUDE.md` | **全局铁律立即生效；按需挂钩子**：在 `settings.json` 中按需接入 `self_protect_hook.py` 与 `stop_verify_gate.py`（均原生自动识别 Claude Code JSON 协议） |

---

## 运行跨平台测试

```bash
python3 -X utf8 -m unittest discover -s tests -p "test_*.py" -v
```

全套 18 项跨平台单元测试通过 [GitHub Actions](.github/workflows/ci.yml) 在 **Windows、macOS、Linux** 三系统上自动实跑验证（每个系统实跑 17 项，自动跳过 1 项异构系统专属安装测试）。

---

## 隐私边界与开源协议

- **核心护栏纯本地、零遥测**：所有护栏钩子与本地自进化/巡检脚本仅用 Python 3.10+ 标准库在本地运行，零联网请求，巡检输出仅记录结构化信号计数而不转储原始对话全文。
- **跨模型盲审说明**：`scripts/blind-review.py` 为可选封装工具，按你指定的审稿 CLI（Codex / Claude / Gemini / Kimi）调用，遵循该 CLI 本身的认证与联网策略。
- 基于 [MIT License](LICENSE) 开源，欢迎提 Issue 和 PR 一起完善！
