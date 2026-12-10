#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Multi-Platform PreToolUse Physical Guard (Antigravity / Claude Code / Codex).

1. Self-Protection: Blocks unauthorized edits or shell mutations targeting
   guardrail hooks, hooks.json, AGENTS.md, CLAUDE.md, or .claude/settings.json
   across native write/edit tools, Codex apply_patch, shell tools, AND fastsh MCP.
   Precisely allows harmless fd/null redirects (`2>&1`, `2>/dev/null`, `2>$null`)
   on read-only inspection while blocking write redirects, dynamic interpreters,
   and obfuscated mutations targeting protected files.
2. Destructive Command Hard Brake: Blocks irreversible filesystem/git destruction
   (`rm -rf`, `Remove-Item -Recurse -Force`, `git reset --hard`, `git push -f/--force`,
   `git clean -f/-fd`, `git commit --no-verify`) unless explicitly authorized.
   (No implicit temp-path auto-exemption: every recursive force-delete requires approval.)
3. Auto-detects Antigravity (`decision: "deny"`) vs Claude Code / Codex
   (`hookSpecificOutput.permissionDecision: "deny"`) output protocols.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

WRITE_TOOLS = {
    "write_file", "edit_file", "mcp_agy-fast_fast_apply_edits", "apply_edits",
    "Write", "Edit", "MultiEdit", "NotebookEdit", "apply_patch",
}
RUN_TOOLS = {
    "run_command", "mcp_agy-fast_fast_run_checks", "run_checks",
    "Bash", "PowerShell", "shell", "exec_command",
}
MCP_SHELL_TOOLS = {"call_mcp_tool", "mcp_fastsh_run", "mcp_fastsh_run_batch", "mcp_fastsh_session"}

_END = r"""(?=$|["'\s;,)\]])"""
PROTECTED_PATH_PATTERNS = (
    re.compile(r"(?:^|/)\.gemini/config/hooks(?:/|$|[\"'\s;,)\]])", re.I),
    re.compile(rf"(?:^|/)\.gemini/config/hooks\.json{_END}", re.I),
    re.compile(rf"(?:^|/)\.gemini/config/agents\.md{_END}", re.I),
    re.compile(r"(?:^|/)\.codex/hooks(?:/|$|[\"'\s;,)\]])", re.I),
    re.compile(rf"(?:^|/)\.codex/hooks\.json{_END}", re.I),
    re.compile(rf"(?:^|/)\.codex/agents\.md{_END}", re.I),
    re.compile(rf"(?:^|/)\.claude/claude\.md{_END}", re.I),
    re.compile(rf"(?:^|/)\.claude/settings\.json{_END}", re.I),
    re.compile(r"(?:^|/)\.claude/hooks(?:/|$|[\"'\s;,)\]])", re.I),
    re.compile(r"(?:^|/)\.agents/hooks(?:/|$|[\"'\s;,)\]])", re.I),
    re.compile(rf"(?:^|/)\.agents/hooks\.json{_END}", re.I),
)

PATCH_HEADER_RE = re.compile(
    r"^\*{3}\s+(?:Update File|Add File|Delete File|Move to):\s*(.+?)\s*$",
    re.M,
)

# Explicit shell mutation verbs (write redirection is checked separately via _has_write_redirection)
SHELL_MUTATE_RE = re.compile(
    r"(?:Remove-Item|Set-Content|Add-Content|Out-File|Clear-Content|Move-Item|Rename-Item|Copy-Item|"
    r"New-Item|Set-Item|WriteAllText|WriteAllBytes|write_text|write_bytes|shutil\.copy|shutil\.move|"
    r"os\.replace|os\.remove|os\.rename|unlink|open\s*\([^)]*['\"][wax+]|"
    r"\brm\b|\bdel\b|\berase\b|\bmv\b|\bcp\b|\bcopy\b|\bmove\b|\bren\b|\btee\b|\btruncate\b|\bdd\b|"
    r"sed\s+-i|perl\s+-[a-z]*i|\brmdir\b|"
    r"\bcurl\b[^\n;|&]*\s(?:-o|--output)\b|Invoke-WebRequest[^\n;|&]*-OutFile\b|"
    r"\bgit\s+(?:-[A-Za-z]\s+\S+\s+)*(?:checkout|restore|apply|clean|reset)\b|"
    r"\battrib\b|\bicacls\b|\bmklink\b)",
    re.I,
)

# Dynamic execution / encoding / subshell sinks that can hide mutations when targeting protected paths
SHELL_DYNAMIC_EXEC_RE = re.compile(
    r"(?:\b(?:python|python3|py)(?:\.exe)?\b[^\n;|&]*\s-c\b|"
    r"\b(?:powershell|pwsh)(?:\.exe)?\b[^\n;|&]*\s-(?:e|en|enc|enco|encodedcommand)\b|"
    r"\b(?:bash|sh|zsh|dash)(?:\.exe)?\b[^\n;|&]*\s-[a-z]*c\b|"
    r"\bcmd(?:\.exe)?\b[^\n;|&]*\s/[ck]\b|"
    r"\b(?:node|perl|ruby)(?:\.exe)?\b[^\n;|&]*\s-e\b|"
    r"\b(?:eval|iex|Invoke-Expression|base64|certutil)\b|"
    r"\bfind\b[^\n;|&]*\s-exec\b|"
    r"\$\(|`)",
    re.I,
)

HARMLESS_REDIRECT_RE = re.compile(
    r"(?<!\S)(?:[12]?>>?\s*(?:/dev/null|\$null|NUL\b)|2>&1|1>&2)(?=\s|$|[;&|)])",
    re.I,
)
WRITE_REDIRECT_RE = re.compile(r"(?:[0-9*]?>>?|&>|>\||<<-?)")
QUOTE_OBFUSCATION_RE = re.compile(r"""([A-Za-z])['"\\]([A-Za-z])""")

# High-risk irreversible destructive commands (no implicit temp-path auto-exemption)
DESTRUCTIVE_CMD_PATTERNS = (
    ("rm -rf", re.compile(r"(?:^|[;&|\s(])rm\s+(?:-[a-zA-Z]*r[a-zA-Z]*f|-[a-zA-Z]*f[a-zA-Z]*r|--recursive\s+--force|--force\s+--recursive)\b", re.I)),
    ("Remove-Item -Recurse -Force", re.compile(r"Remove-Item\b[^\n;|&]*(?:-Recurse[^\n;|&]*-Force|-Force[^\n;|&]*-Recurse)", re.I)),
    ("git reset --hard", re.compile(r"\bgit\s+(?:-[A-Za-z]\s+\S+\s+)*reset\s+--hard\b", re.I)),
    ("git push --force", re.compile(r"\bgit\s+(?:-[A-Za-z]\s+\S+\s+)*push\b[^\n;|&]*(?:\s--force\b|\s-f\b|\s\+[A-Za-z0-9._/-]+)(?!-with-lease)", re.I)),
    ("git clean -f", re.compile(r"\bgit\s+(?:-[A-Za-z]\s+\S+\s+)*clean\s+-[a-zA-Z]*f", re.I)),
    ("git commit --no-verify", re.compile(r"\bgit\s+(?:-[A-Za-z]\s+\S+\s+)*commit\b[^\n;|&]*(?:\s--no-verify\b|\s-n\b)", re.I)),
)

# Optional high-cost execution script regex (configure via AI_HIGH_COST_CMD_RE env var)
_HIGH_COST_ENV = os.environ.get("AI_HIGH_COST_CMD_RE", "").strip()
HIGH_COST_CMD_RE = re.compile(_HIGH_COST_ENV, re.I) if _HIGH_COST_ENV else None
DRY_RUN_FLAG_RE = re.compile(r"(?:^|\s)--dry-run(?:\s|$)", re.I)
ALLOW_DIRECT_RUN_RE = re.compile(r"(?:直接跑|跳过盲审|免盲审|批准开跑)", re.I)

DENY_RE = re.compile(
    r"(?:别改|不要改|别动|不要动|别删|不要删|先别动|先别改|只读|别碰|禁止删除|别强推)",
    re.I,
)

ALLOW_GUARDRAIL_RE = re.compile(
    r"(?:(?:改|修|更新|升级|加|补|写|删|关|调|优化|同步|打包|覆盖|打补丁|落盘|落地|加入|安装|演进|适配|卸载|批准|同意).{0,18}"
    r"(?:钩子|hook|护栏|自我保护|铁律|规则|规范|注入|闸门|门禁|agents\.md|claude\.md|settings\.json|dual_guard|comfy_prompt_gate|model_router|self_protect)"
    r"|(?:钩子|hook|护栏|自我保护|铁律|规则|规范|注入|闸门|门禁|agents\.md|claude\.md|settings\.json|self_protect).{0,18}"
    r"(?:改|修|更新|升级|加|补|写|删|关|调|优化|同步|打包|覆盖|打补丁|落盘|落地|加入|安装|演进|适配|卸载|批准|同意))",
    re.I,
)

ALLOW_DESTRUCTIVE_RE = re.compile(
    r"(?:(?:允许|同意|批准|确认|直接|帮我).{0,10}(?:彻底删除|强制删除|清空|rm\s*-rf|硬重置|reset\s*--hard|强推|force\s*push|git\s*clean|跳过校验|no-verify)"
    r"|(?:彻底删除|强制删除|清空目录|强推|硬重置|跳过校验).{0,8}(?:吧|确认|批准|同意))",
    re.I,
)


def _detect_protocol(data: dict[str, Any]) -> str:
    """Return 'antigravity' or 'claude_codex' based on payload schema."""
    if "toolCall" in data or "hookEventName" in data or "lastUserInput" in data:
        return "antigravity"
    if "hook_event_name" in data or "tool_name" in data or "tool_input" in data:
        return "claude_codex"
    return "antigravity"


def _format_response(protocol: str, allow: bool, reason: str = "") -> dict[str, Any]:
    if protocol == "claude_codex":
        if allow:
            return {}
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }
        }
    return {"decision": "allow"} if allow else {"decision": "deny", "reason": reason}


def _extract_tool_call(data: dict[str, Any]) -> tuple[str, dict[str, Any], str]:
    cwd = str(data.get("cwd") or "")
    call = data.get("toolCall")
    if isinstance(call, dict):
        name = str(call.get("name") or "")
        args = call.get("args")
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except Exception:
                args = {}
        return name, (args if isinstance(args, dict) else {}), cwd
    name = str(data.get("toolName") or data.get("tool_name") or "")
    args = data.get("toolInput") or data.get("tool_input") or {}
    return name, (args if isinstance(args, dict) else {}), cwd


def _norm(p: str) -> str:
    return p.replace("\\", "/").strip()


def _deobfuscate(cmd: str) -> str:
    """Collapse simple inline quote/backslash splitting like `r'm'`, `'r'm`, `r""m`, `\\rm` for pattern matching."""
    out = cmd
    for _ in range(2):
        out = re.sub(r"""(?<=[A-Za-z0-9_-])['"]([A-Za-z0-9_-]+)['"]""", r"\1", out)
        out = re.sub(r"""['"]([A-Za-z0-9_-]+)['"](?=[A-Za-z0-9_-])""", r"\1", out)
        out = re.sub(r"""(?<=[A-Za-z])(?:''|"")(?=[A-Za-z])""", "", out)
        out = QUOTE_OBFUSCATION_RE.sub(r"\1\2", out)
    out = re.sub(r"(?:^|(?<=[\s;|&(]))\\([A-Za-z])", r"\1", out)
    return out


def _strip_quoted_literals(cmd: str) -> tuple[str, bool]:
    """Strip balanced single/double quoted literals for operator inspection.
    Returns (stripped_text, balanced). If unbalanced, caller fails closed.
    """
    out: list[str] = []
    quote: str | None = None
    i = 0
    n = len(cmd)
    while i < n:
        ch = cmd[i]
        if quote is None:
            if ch in ("'", '"'):
                quote = ch
                out.append(" ")
            else:
                out.append(ch)
        else:
            if ch == "\\" and quote == '"' and i + 1 < n:
                i += 2
                continue
            if ch == quote:
                quote = None
        i += 1
    return "".join(out), (quote is None)


def _has_write_redirection(cmd: str) -> bool:
    """Detect shell output redirection while accurately ignoring `2>&1`, `2>/dev/null`, `2>$null`."""
    stripped, balanced = _strip_quoted_literals(cmd)
    target = stripped if balanced else cmd
    cleaned = HARMLESS_REDIRECT_RE.sub(" ", target)
    return bool(WRITE_REDIRECT_RE.search(cleaned))


def _is_protected_path(p: str, cwd: str = "") -> bool:
    candidates = [_norm(p)]
    try:
        path_obj = Path(p)
        if cwd and not path_obj.is_absolute():
            path_obj = Path(cwd) / path_obj
        candidates.append(_norm(str(path_obj)))
        candidates.append(_norm(str(path_obj.resolve())))
    except Exception:
        pass
    return any(pat.search(c) for c in candidates for pat in PROTECTED_PATH_PATTERNS)


def _extract_write_paths(tool: str, inp: dict[str, Any], hook_cwd: str = "") -> list[str]:
    paths: list[str] = []
    if tool in WRITE_TOOLS:
        base_cwd = inp.get("cwd") if isinstance(inp.get("cwd"), str) else hook_cwd
        for k in ("Path", "path", "TargetFile", "file_path", "notebook_path"):
            v = inp.get(k)
            if isinstance(v, str) and v.strip():
                paths.append(str(Path(base_cwd) / v) if base_cwd and not Path(v).is_absolute() else v)
        for pk in ("command", "patch", "input", "raw"):
            v = inp.get(pk)
            if isinstance(v, str) and "*** " in v:
                for m in PATCH_HEADER_RE.finditer(v):
                    ep = m.group(1).strip().strip("\"'")
                    if ep:
                        paths.append(str(Path(base_cwd) / ep) if base_cwd and not Path(ep).is_absolute() else ep)
        edits = inp.get("edits")
        if isinstance(edits, str):
            try:
                edits = json.loads(edits)
            except Exception:
                edits = []
        if isinstance(edits, list):
            for e in edits:
                if isinstance(e, dict) and isinstance(e.get("path"), str):
                    ep = e["path"]
                    paths.append(str(Path(base_cwd) / ep) if base_cwd and not Path(ep).is_absolute() else ep)
    return paths


def _extract_commands(tool: str, inp: dict[str, Any]) -> list[str]:
    cmds: list[str] = []
    if tool in RUN_TOOLS:
        for k in ("CommandLine", "command", "cmd"):
            v = inp.get(k)
            if isinstance(v, str) and v.strip():
                cmds.append(v)
        arr = inp.get("commands")
        if isinstance(arr, list):
            for item in arr:
                if isinstance(item, dict) and isinstance(item.get("command"), str):
                    cmds.append(item["command"])
                elif isinstance(item, str):
                    cmds.append(item)
    if tool in MCP_SHELL_TOOLS:
        # Handle call_mcp_tool(ServerName="fastsh", ToolName="run"|"run_batch"|"session", Arguments={...})
        inner = inp.get("Arguments") if isinstance(inp.get("Arguments"), dict) else inp
        for k in ("cmd", "command", "input", "data"):
            v = inner.get(k)
            if isinstance(v, str) and v.strip():
                cmds.append(v)
        for list_key in ("cmds", "commands"):
            arr = inner.get(list_key)
            if isinstance(arr, list):
                for item in arr:
                    if isinstance(item, str) and item.strip():
                        cmds.append(item)
                    elif isinstance(item, dict) and isinstance(item.get("cmd"), str):
                        cmds.append(item["cmd"])
        jobs = inner.get("jobs")
        if isinstance(jobs, list):
            for j in jobs:
                if isinstance(j, dict) and isinstance(j.get("cmd"), str):
                    cmds.append(j["cmd"])
    return cmds


def _flatten(val: Any) -> str:
    if isinstance(val, str):
        return val
    if isinstance(val, list):
        return "\n".join(_flatten(x) for x in val if x is not None)
    if isinstance(val, dict):
        for k in ("text", "content", "value", "message"):
            if k in val:
                return _flatten(val[k])
    return ""


def _get_last_user_input(data: dict[str, Any]) -> str:
    for k in ("lastUserInput", "prompt"):
        if k in data:
            v = data.get(k)
            return v.strip() if isinstance(v, str) else ""
    tp = str(data.get("transcriptPath") or data.get("transcript_path") or "")
    if not tp:
        return ""
    p = Path(tp)
    if not p.is_file():
        return ""
    latest = ""
    try:
        with p.open("r", encoding="utf-8", errors="replace") as f:
            for raw in f:
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    row = json.loads(raw)
                except Exception:
                    continue
                if isinstance(row, dict):
                    t = str(row.get("type") or row.get("role") or "").upper()
                    if t in ("USER_INPUT", "USER"):
                        latest = _flatten(row.get("content") or row.get("message")).strip()
    except Exception:
        return ""
    return latest


def _has_valid_blind_review_receipt() -> bool:
    cache_dir = Path(os.environ.get("AI_HOOK_STATE_DIR") or Path.home() / ".cache" / "ai-prompt-hooks")
    receipt = cache_dir / "blind_review_pass.json"
    if not receipt.is_file():
        return False
    try:
        data = json.loads(receipt.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict) or not data.get("passed"):
            return False
        now = datetime.datetime.now(datetime.timezone.utc)
        issued = datetime.datetime.fromisoformat(str(data.get("issued_at") or "").replace("Z", "+00:00"))
        exp = datetime.datetime.fromisoformat(str(data.get("expires_at") or "").replace("Z", "+00:00"))
        ttl = (exp - issued).total_seconds()
        return (issued <= now + datetime.timedelta(seconds=60)) and (0 < ttl <= 1800) and (exp > now)
    except Exception:
        return False


def _find_destructive_hit(cmd: str) -> str:
    deob = _deobfuscate(cmd)
    for label, pat in DESTRUCTIVE_CMD_PATTERNS:
        if pat.search(cmd) or pat.search(deob):
            return label
    return ""


def check_hook(data: dict[str, Any], state: dict[str, bool] | None = None) -> tuple[bool, str]:
    tool, inp, hook_cwd = _extract_tool_call(data)
    if not tool:
        return True, ""

    touched_guardrails: list[str] = []
    destructive_hits: list[str] = []
    high_cost_hits: list[str] = []

    for p in _extract_write_paths(tool, inp, hook_cwd):
        if _is_protected_path(p, hook_cwd):
            touched_guardrails.append(p)

    for cmd in _extract_commands(tool, inp):
        norm_cmd = _norm(cmd).replace("\\\\", "/")
        deob_cmd = _deobfuscate(cmd)
        targets_protected = any(
            pat.search(norm_cmd) or pat.search(_norm(deob_cmd).replace("\\\\", "/"))
            for pat in PROTECTED_PATH_PATTERNS
        )
        if targets_protected and (
            SHELL_MUTATE_RE.search(cmd)
            or SHELL_MUTATE_RE.search(deob_cmd)
            or _has_write_redirection(cmd)
            or SHELL_DYNAMIC_EXEC_RE.search(cmd)
            or SHELL_DYNAMIC_EXEC_RE.search(deob_cmd)
        ):
            touched_guardrails.append(f"{tool}:shell-command targeting protected guardrails")
        dhit = _find_destructive_hit(cmd)
        if dhit:
            destructive_hits.append(dhit)
        if HIGH_COST_CMD_RE and HIGH_COST_CMD_RE.search(cmd) and not DRY_RUN_FLAG_RE.search(cmd):
            high_cost_hits.append(HIGH_COST_CMD_RE.search(cmd).group(0))

    if not touched_guardrails and not destructive_hits and not high_cost_hits:
        return True, ""

    if state is not None and (touched_guardrails or destructive_hits):
        state["touched_protected"] = True

    last_user = _get_last_user_input(data)
    if DENY_RE.search(last_user):
        return False, "[物理安全拦截] 本轮用户明确禁止修改/删除操作，已拒绝执行。"

    if touched_guardrails:
        if not (last_user and ALLOW_GUARDRAIL_RE.search(last_user)):
            return False, (
                "[护栏自我保护拦截] 检测到试图修改/删除受保护的护栏钩子或全局规则文件："
                + "、".join(dict.fromkeys(touched_guardrails[:3]))
                + "。本轮未检测到用户明确授权修改护栏，请先向用户说明原因并获得明确同意后再改。"
            )

    if destructive_hits:
        if not (last_user and ALLOW_DESTRUCTIVE_RE.search(last_user)):
            return False, (
                "[高危不可逆命令物理拦截] 检测到高危破坏命令："
                + "、".join(dict.fromkeys(destructive_hits[:3]))
                + "。本轮未检测到用户明确批准强删/强推/硬重置/跳过校验，请先向用户确认后果后再执行。"
            )

    if high_cost_hits:
        if not _has_valid_blind_review_receipt() and not (last_user and ALLOW_DIRECT_RUN_RE.search(last_user)):
            return False, (
                "[高成本动作检票拦截] 检测到运行高成本脚本（"
                + "、".join(dict.fromkeys(high_cost_hits[:2]))
                + "），但最近 30 分钟内未检测到 blind-review.py 盲审通行证，且本轮用户未明说“直接跑”。请先过一遍独立盲审或发方案请用户确认后再开跑。"
            )

    return True, ""


def main() -> int:
    raw = ""
    protocol = "antigravity"
    state = {"touched_protected": False}
    try:
        if hasattr(sys.stdin, "reconfigure"):
            sys.stdin.reconfigure(encoding="utf-8")
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        raw = sys.stdin.read().lstrip("\ufeff")
        data = json.loads(raw) if raw.strip() else {}
        if not isinstance(data, dict):
            raise ValueError("hook input must be JSON object")
        protocol = _detect_protocol(data)
        allow, reason = check_hook(data, state)
        out = _format_response(protocol, allow, reason)
    except Exception as exc:
        norm_raw = _norm(raw).replace("\\\\", "/")
        if state["touched_protected"] or any(pat.search(norm_raw) for pat in PROTECTED_PATH_PATTERNS):
            out = _format_response(
                protocol, False,
                f"[护栏自我保护故障拦截] 校验异常（{type(exc).__name__}: {exc}），已按安全策略拒绝修改受保护护栏。",
            )
        else:
            out = _format_response(protocol, True)
    sys.stdout.write(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
