# Agent Guardrails Kit（AI 防偷懒物理护栏套件）

[![Cross-Platform CI](https://img.shields.io/badge/CI-Windows%20%7C%20macOS%20%7C%20Linux-brightgreen)](.github/workflows/ci.yml)
[![Zero Dependencies](https://img.shields.io/badge/依赖-仅需%20Python%203.10%2B%20标准库-blue)](#快速安装)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

[English](README.md) | 简体中文

**一套零第三方依赖、跨 Windows / macOS / Linux、同时适配 Antigravity / Codex / Claude Code 的 AI 防偷懒物理护栏与跨模型盲审套件。**

---

## 为什么做这套东西？

这是我在一个人折腾 AI 视频制作流水线时，被 AI 逼出来的实战护栏。长对话用久了，AI 总会反复犯几个让人血压飙升的毛病：
- **爱拍马屁、一反问就滑跪**：你随口问一句“你确定吗？”，它不查事实直接道歉改口；
- **改新坏旧、长对话失忆**：按你最新一句改，顺手把前面定好的核心设定改丢了；
- **嘴上喊“已修好”，其实没验证**：脚本语法报错、甚至编造硬盘上不存在的文件路径；
- **卡壳时偷偷绕规矩**：干活受阻时试图改你的规则文件，或者直接 `--no-verify` 跳过检查。

光靠在提示词里“嘴上叮嘱”，长对话一长 AI 还是会忘；**把底线做成代码级钩子（Hooks），才是真管用的硬护栏。**

---

## 5 大核心能力

1. **聊天防跑偏哨兵（`PreInvocation` · `anti_drift_hook`）**
   - 平时闲聊、回“好的”：**0 干扰、不耗额度**。
   - 只在踩到 7 类高频坑时精准响铃：遇难题甩敷衍方案、多轮修改改丢旧设定、写提示词不看模板、报错闭门瞎试、凭旧记忆编结论、连改 2 轮僵硬跑偏（自动触发 `clean-handoff` 清场交接）、以及无新证据反问滑跪。
2. **物理保险锁与高危急刹（`PreToolUse` · `self_protect_hook.py`）**
   - 未经当轮明确授权，直接拦截任何企图修改/删除护栏脚本、`hooks.json`、`AGENTS.md`、`CLAUDE.md` 的操作；
   - 精准放行纯粹的只读查看（如 `ls`/`fd`/`rg`），同时严防命令拼接、重定向、解释器夹带（`&&`、`;`、`>`、`python -c`）等绕过手法；
   - 硬拦截 `rm -rf`、`git reset --hard`、`git push --force`、`git commit --no-verify` 等不可逆危险命令。
3. **出门硬验收门禁（`Stop` · `stop_verify_gate.py`）**
   - AI 准备收尾交差前，自动对本轮修改过的 `.py` / `.json` / `.ps1` / `.sh` 做语法校验；
   - 自动核查回复里引用的本地 `file:///` 路径是否真实存在（兼容 Windows 与 macOS/Linux），拦截“编假路径”；自带熔断机制防死循环。
4. **蒙眼跨模型挑刺器（`scripts/blind-review.py`）**
   - 在隔离空目录里调用 Codex / Claude / Gemini / Kimi，剥离聊天立场客观抓 P0/P1 硬伤，防止“自己夸自己写得好”。
5. **本地口癖学习 & 24 小时只读巡检（`dual_guard_evolve.py` & `audit_ai_bypasses.py`）**
   - 纯本地悄悄学习你的高频追问/纠偏口癖（自动剥离人名和路径，绝不上传）；
   - 一键扫描近 24 小时对话里的偷懒/吐槽信号，报告不记任何私密原文。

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
