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

## 12 项实装核心能力

### 1. 聊天时的“零噪音自动哨兵”（`PreInvocation` · 平时闲聊 0 干扰，踩坑才触发，共 8 项）
- **防一问就顺从（反问防滑跪）**：你没给新证据只是反问质疑时，拦住 AI 别直接道歉改口，必须先查实据。
- **防偷懒敷衍（先挖本质）**：问难题/排障/做方案时，催它先查事实抓根因，缺信息一次只问一题。
- **防改新坏旧（多轮防跑偏）**：连续纠偏时锁住前面已定好的核心基础，防止覆盖旧设定。
- **遇报错/卡壳自动逼去调研**：报错或连试两次不行，严禁闭门盲试，强制去查近 30–60 天 GitHub 与官方进阶解法。
- **技术选型防背旧账**：聊插件、工具、新模型时，禁凭老记忆瞎编，强制先查近 30–60 天实测与翻车坑。
- **写提示词/Skill 强制读模板 + 跨构审查**：写词前先开模板、改前白话报备、落盘前送异构模型挑刺。
- **复杂/改僵任务自动「清场派干净子代理」**：连改 2 轮不对味（或你喊清场），自动剥离废稿浓缩 4 格交接包、经你确认后派干净子代理重来（吃力时还提醒升档 Pro）。
- **模型档位智能升降提醒**：遇大架构/深度审计提醒切 High 档或 `/boost`；转回轻量日常任务提醒切回 Medium 省额度。

### 2. 动手与交差时的“两道代码级物理闸门”
- **物理保险锁 & 乱改急刹（`PreToolUse` · `self_protect_hook.py`）**：未经当轮明确授权，直接拦死改护栏/家规、`rm -rf`、强推、`--no-verify`；精准放行纯只读查看（`ls`/`fd`/`rg`），严防命令拼接与重定向绕过。
- **出门硬验收门禁（`Stop` · `stop_verify_gate.py`）**：交差前自动验 `.py`/`.json`/`.ps1`/`.sh` 语法，核查回复中本地 `file:///` 路径是否真实存在（兼容 Win/Mac/Linux），自带熔断防死循环。

### 3. 配套的 2 项本地增强工具
- **蒙眼跨模型盲审器（`scripts/blind-review.py`）**：空目录隔离调用 Codex / Claude / Gemini / Kimi，剥离聊天立场只抓 P0/P1 真硬伤，修完才签发通行证。
- **本地口癖自适应学习 & 24 小时偷懒巡检（`dual_guard_evolve.py` & `audit_ai_bypasses.py`）**：纯本地学你的个人纠偏口癖、随时扫近 24 小时偷懒信号，全程 0 隐私上传。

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
