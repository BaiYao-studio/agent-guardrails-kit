# Agent Guardrails Kit（AI 防偷懒物理护栏套件）

[![Cross-Platform CI](https://img.shields.io/badge/CI-Windows%20%7C%20macOS%20%7C%20Linux-brightgreen)](.github/workflows/ci.yml)
[![Zero Dependencies](https://img.shields.io/badge/依赖-仅需%20Python%203.10%2B%20标准库-blue)](#快速安装)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

[English](README.md) | 简体中文

**一套零第三方依赖、跨 Windows / macOS / Linux、同时适配 Antigravity / Codex / Claude Code 的 AI 防偷懒物理护栏与跨模型盲审套件。**

![前后对比图](docs/images/before-after.png)

---

## 为什么做这套东西？

这是我在一个人折腾 AI 视频制作流水线时，被 AI 逼出来的实战护栏。长对话用久了，AI 总会反复犯三大顽疾：
- **一问就顺从**：随口反问一句“你确定吗？”，它不查事实直接滑跪道歉改口，甚至顺着错误前提拍马屁；
- **爱偷懒瞎蒙**：遇报错闭门硬试不去查最新资料、写提示词不看模板、语法报错甚至编假路径仍自信满满喊“已修好”；
- **乱改文件改僵**：多轮修改顺手把前面定好的设定改丢、越改越僵，卡壳时还试图偷改你的规则文件或强推删库。

光靠在提示词里“嘴上叮嘱”，长对话一长 AI 还是会忘；**把底线做成代码级钩子（Hooks），才是真管用的硬护栏。**

![四道物理护栏架构图](docs/images/architecture.png)

---

## 两套协同体系（12 项实装能力）

### 第一套 · 思考与派活体系（先调研 + 剖析本质 → 再按需判断是否开干净子代理）
1. **先调研与剖析本质（`PreInvocation` · `anti_drift_hook` + `GLOBAL_RULES.md`，平时闲聊 0 干扰）**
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
   - 空目录隔离调用 Codex / Claude / Gemini / Kimi 零立场抓 P0/P1 真硬伤，修完才签发通行证；
   - 本机悄悄学你的个人纠偏口癖 + 24h 只读偷懒巡检，全程 0 隐私上传。

---

## 三端支持一览

| 客户端 | 一键安装器自动完成 | 说明 |
| :--- | :--- | :--- |
| **Antigravity** | 安装全套钩子 + `blind-review.py` + 无损注册 `PreInvocation` / `PreToolUse` / `Stop` 至 `hooks.json` + 追加全局铁律 + 安装 `clean-handoff` 技能 | 重启客户端即刻生效 |
| **Codex** | 安装钩子脚本至 `~/.codex/hooks/guardrails-kit/` + 追加全局铁律至 `AGENTS.md` | 需在 Codex 设置中将 `UserPromptSubmit` 指向 `anti_drift_hook.py` |
| **Claude Code** | 追加全局铁律至 `~/.claude/CLAUDE.md` | `self_protect_hook.py` 与 `stop_verify_gate.py` 原生兼容 Claude Code 协议，按需接入 `settings.json` 即可 |

---

## 快速安装

**前提**：电脑已安装 Python 3.10+。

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

> **无损安全承诺**：安装前先校验 Python 版本与现有 `hooks.json`，修改前自动生成带时间戳的 `.bak-*` 备份，兼容软链接 dotfiles 管理，绝不覆盖你原有的其他钩子和个人口癖表。

### 无损卸载
- **Windows**：`powershell -NoProfile -ExecutionPolicy Bypass -File .\uninstall.ps1`
- **macOS / Linux**：`./uninstall.sh`

---

## 运行跨平台测试

```bash
python3 -X utf8 -m unittest discover -s tests -p "test_*.py" -v
```

本项目通过 [GitHub Actions](.github/workflows/ci.yml) 在 **Windows、macOS、Linux** 三系统上自动实跑全套测试。

---

## 隐私与开源协议

- **100% 本地运行**：零联网遥测、零隐私上传、巡检报告绝不落盘对话原文。
- 基于 [MIT License](LICENSE) 开源，欢迎提 Issue 和 PR 一起完善！
