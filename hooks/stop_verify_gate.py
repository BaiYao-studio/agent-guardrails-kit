#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cross-Platform Stop Verification Gate (Antigravity & Claude Code / Codex).

Zero-dependency deterministic exit gate:
  - Hard loop-prevention fuse: allows at most 1 post-fix re-check on Antigravity
    (executionNum >= 2 always allows) and immediately allows on Claude Code
    stop_hook_active.
  - Immediately allows on non-normal termination (USER_CANCELED, ERROR, MAX_INVOCATIONS).
  - Zero overhead on pure chat / creative writing / doc-only turns.
  - Extracts edited paths across native write/edit tools, batch apply_edits,
    relative paths (resolved against tool/hook cwd), and Codex apply_patch.
  - Runs deterministic syntax checks on edited .py / .json / .ps1 files
    (all .ps1 files checked in a single PowerShell invocation).
  - Verifies local `file:///` links in the final reply exist on disk.
  - When guardrail/rule files were edited: runs check-system-drift.py (<1s).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
from pathlib import Path
from typing import Any

CODE_EXTS = {".py", ".json", ".ps1", ".sh"}
WRITE_TOOL_RE = re.compile(
    r"(?:write_file|edit_file|apply_edits|apply_patch|\bWrite\b|\bEdit\b|\bMultiEdit\b|\bNotebookEdit\b)",
    re.I,
)
PATCH_HEADER_RE = re.compile(
    r"^\*{3}\s+(?:Update File|Add File|Move to):\s*(.+?)\s*$",
    re.M,
)
ABS_PATH_RE = re.compile(
    r'["\']((?:[A-Za-z]:[/\\]|/)[^"\'\r\n]+?\.(?:py|json|ps1|sh|md))["\']',
    re.I,
)
FENCED_CODE_RE = re.compile(r"(?:```|~~~)[\s\S]*?(?:```|~~~)")
FILE_URI_RE = re.compile(r"file:///((?:[A-Za-z]:/|[^/\s)\"'<>#][^)\s\"'<>#]*)[^)\s\"'<>#]*)", re.I)
GUARDRAIL_TOUCH_RE = re.compile(
    r"(?:anti_drift_hook\.py|self_protect_hook\.py|stop_verify_gate\.py|AGENTS\.md|CLAUDE\.md|GLOBAL_RULES\.md|hooks\.json|settings\.json)",
    re.I,
)
_DRIFT_ENV = os.environ.get("AI_DRIFT_CHECK_SCRIPT", "").strip()
DRIFT_SCRIPT = Path(_DRIFT_ENV) if _DRIFT_ENV else None


def _detect_protocol(data: dict[str, Any]) -> str:
    if "terminationReason" in data or "continuationActive" in data or "executionNum" in data or "transcriptPath" in data:
        return "antigravity"
    return "claude_code"


def _emit(protocol: str, block: bool, reason: str = "") -> int:
    if not block:
        sys.stdout.write("{}\n")
        sys.stdout.flush()
        return 0
    if protocol == "antigravity":
        out = {"decision": "continue", "reason": reason}
    else:
        out = {"decision": "block", "reason": reason}
    sys.stdout.write(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n")
    sys.stdout.flush()
    return 0


def _resolve_candidate(raw_path: str, base_cwd: str) -> Path | None:
    cleaned = raw_path.strip().strip("\"'")
    if not cleaned:
        return None
    try:
        p = Path(cleaned)
        if not p.is_absolute() and base_cwd:
            p = Path(base_cwd) / p
        if p.is_file():
            return p
    except Exception:
        return None
    return None


def _collect_paths_from_obj(obj: Any, base_cwd: str, out: set[Path]) -> None:
    """Recursively harvest edited file paths (including relative paths & apply_patch) from structured tool args."""
    if isinstance(obj, dict):
        local_cwd = obj.get("cwd") if isinstance(obj.get("cwd"), str) and obj.get("cwd").strip() else base_cwd
        for k in ("Path", "path", "TargetFile", "file_path", "notebook_path"):
            v = obj.get(k)
            if isinstance(v, str):
                cand = _resolve_candidate(v, local_cwd)
                if cand is not None:
                    out.add(cand)
        for pk in ("command", "patch", "input", "raw", "arguments"):
            v = obj.get(pk)
            if isinstance(v, str):
                if "*** " in v:
                    for m in PATCH_HEADER_RE.finditer(v):
                        cand = _resolve_candidate(m.group(1), local_cwd)
                        if cand is not None:
                            out.add(cand)
                stripped = v.strip()
                if stripped.startswith("{") and stripped.endswith("}"):
                    try:
                        parsed = json.loads(stripped)
                        if isinstance(parsed, dict):
                            _collect_paths_from_obj(parsed, local_cwd, out)
                    except Exception:
                        pass
        edits = obj.get("edits")
        if isinstance(edits, str):
            try:
                edits = json.loads(edits)
            except Exception:
                edits = None
        if isinstance(edits, list):
            for e in edits:
                _collect_paths_from_obj(e, local_cwd, out)
        for v in obj.values():
            if isinstance(v, (dict, list)):
                _collect_paths_from_obj(v, local_cwd, out)
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, (dict, list)):
                _collect_paths_from_obj(item, base_cwd, out)


def _extract_turn_events(transcript_path: Path, hook_cwd: str = "") -> tuple[set[Path], str]:
    """Stream transcript JSONL keeping only rows from the latest USER_INPUT turn."""
    if not transcript_path.is_file():
        return set(), ""
    turn_rows: list[dict[str, Any]] = []
    try:
        with transcript_path.open("r", encoding="utf-8-sig", errors="replace") as f:
            for raw in f:
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    obj = json.loads(raw)
                except Exception:
                    continue
                if not isinstance(obj, dict):
                    continue
                t = str(obj.get("type") or obj.get("role") or "").upper()
                if t in ("USER_INPUT", "USER"):
                    turn_rows = []
                else:
                    turn_rows.append(obj)
    except Exception:
        return set(), ""

    edited_paths: set[Path] = set()
    last_assistant_text = ""

    for row in turn_rows:
        blob = json.dumps(row, ensure_ascii=False)
        if WRITE_TOOL_RE.search(blob):
            _collect_paths_from_obj(row, hook_cwd, edited_paths)
            for m in ABS_PATH_RE.finditer(blob):
                raw_p = m.group(1).replace("\\\\", "\\")
                cand = _resolve_candidate(raw_p, hook_cwd)
                if cand is not None:
                    edited_paths.add(cand)
        t = str(row.get("type") or row.get("role") or "").upper()
        if t in ("ASSISTANT", "MODEL", "MODEL_RESPONSE", "RESPONSE", "PLANNER_RESPONSE"):
            content = row.get("content") or row.get("text") or row.get("message") or ""
            if isinstance(content, str) and content.strip():
                last_assistant_text = content
            elif isinstance(content, list):
                parts = [str(x.get("text") or "") for x in content if isinstance(x, dict)]
                joined = "\n".join(p for p in parts if p)
                if joined.strip():
                    last_assistant_text = joined

    return edited_paths, last_assistant_text


def _check_syntax(paths: set[Path]) -> list[str]:
    errors: list[str] = []
    ps_files: list[Path] = []
    for p in sorted(paths):
        ext = p.suffix.lower()
        if ext not in CODE_EXTS or not p.is_file():
            continue
        if ext == ".py":
            try:
                src = p.read_text(encoding="utf-8-sig")
                compile(src, str(p), "exec")
            except Exception as exc:
                errors.append(f"Python 语法错误 ({p.name}): {exc}")
        elif ext == ".json":
            try:
                json.loads(p.read_text(encoding="utf-8-sig"))
            except Exception as exc:
                errors.append(f"JSON 语法错误 ({p.name}): {exc}")
        elif ext == ".ps1":
            ps_files.append(p)
        elif ext == ".sh":
            sh_exe = shutil.which("bash") or shutil.which("sh")
            if sh_exe:
                try:
                    r = subprocess.run([sh_exe, "-n", str(p)], capture_output=True, timeout=5)
                    if r.returncode != 0:
                        msg = (r.stderr or r.stdout or b"").decode("utf-8", errors="replace").strip()
                        errors.append(f"Shell 语法错误 ({p.name}): {msg[:160]}")
                except Exception:
                    pass

    if ps_files:
        ps_exe = shutil.which("powershell") or shutil.which("pwsh")
        if ps_exe:
            # Check all edited .ps1 files in a single PowerShell invocation (fast + no 5-file cap)
            ps_script = (
                "[Console]::InputEncoding=[System.Text.Encoding]::UTF8;"
                "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8;"
                "$files=([Console]::In.ReadToEnd() -split \"`r?`n\") | Where-Object { $_.Trim() -ne '' };"
                "$rc=0;"
                "foreach($f in $files){"
                "  $e=$null;"
                "  [System.Management.Automation.Language.Parser]::ParseFile($f,[ref]$null,[ref]$e)|Out-Null;"
                "  if($e.Count -gt 0){"
                "    $name=[System.IO.Path]::GetFileName($f);"
                "    Write-Output ($name + '::' + $e[0].Message);"
                "    $rc=1;"
                "  }"
                "};"
                "exit $rc"
            )
            cmd = [ps_exe, "-NoProfile", "-Command", ps_script]
            try:
                payload = ("\n".join(str(p) for p in ps_files) + "\n").encode("utf-8")
                r = subprocess.run(cmd, input=payload, capture_output=True, timeout=8)
                if r.returncode != 0:
                    out = (r.stdout or r.stderr or b"").decode("utf-8", errors="replace").strip()
                    added = False
                    for line in out.splitlines()[:5]:
                        if "::" in line:
                            fname, msg = line.split("::", 1)
                            errors.append(f"PowerShell 语法错误 ({fname}): {msg[:160]}")
                            added = True
                        elif line.strip():
                            errors.append(f"PowerShell 语法错误: {line.strip()[:160]}")
                            added = True
                    if not added:
                        errors.append(f"PowerShell 语法校验异常退出 (exit={r.returncode})")
            except Exception:
                pass
    return errors


def _check_phantom_links(reply_text: str) -> list[str]:
    if not reply_text:
        return []
    cleaned = FENCED_CODE_RE.sub("", reply_text)
    missing: list[str] = []
    seen: set[str] = set()
    for m in FILE_URI_RE.finditer(cleaned):
        decoded = urllib.parse.unquote(m.group(1))
        if not re.match(r"^[A-Za-z]:/", decoded):
            decoded = "/" + decoded.lstrip("/")
        if decoded in seen or "..." in decoded or "<" in decoded:
            continue
        seen.add(decoded)
        try:
            if not Path(decoded).exists():
                missing.append(decoded)
        except Exception:
            pass
    return missing[:3]


def main() -> int:
    try:
        if hasattr(sys.stdin, "reconfigure"):
            sys.stdin.reconfigure(encoding="utf-8")
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        raw = sys.stdin.read().lstrip("\ufeff")
        data = json.loads(raw) if raw.strip() else {}
        if not isinstance(data, dict):
            return _emit("antigravity", False)
    except Exception:
        return _emit("antigravity", False)

    protocol = _detect_protocol(data)

    # Loop-prevention fuse:
    # - Antigravity: allow 1 re-check after a fix (exec_num == 1), hard-stop at exec_num >= 2.
    # - Claude Code: stop_hook_active is boolean, so immediately allow on re-entry.
    try:
        exec_num = int(data.get("executionNum") or 0)
    except (TypeError, ValueError):
        exec_num = 0
    if protocol == "antigravity":
        if exec_num >= 2:
            return _emit(protocol, False)
        if data.get("fullyIdle") is False:
            return _emit(protocol, False)
        if data.get("continuationActive") and exec_num == 0:
            return _emit(protocol, False)
        term = str(data.get("terminationReason") or "")
        if term and term != "NO_TOOL_CALL":
            return _emit(protocol, False)
    else:
        if data.get("stop_hook_active"):
            return _emit(protocol, False)

    tp_raw = str(data.get("transcriptPath") or data.get("transcript_path") or "")
    hook_cwd = str(data.get("cwd") or "")
    edited_paths: set[Path] = set()
    last_reply = ""
    if tp_raw:
        edited_paths, last_reply = _extract_turn_events(Path(tp_raw), hook_cwd)
    direct_msg = data.get("last_assistant_message")
    if isinstance(direct_msg, str) and direct_msg.strip():
        last_reply = direct_msg
    if not edited_paths and not last_reply:
        return _emit(protocol, False)
    failures: list[str] = []

    if edited_paths:
        failures.extend(_check_syntax(edited_paths))

    phantoms = _check_phantom_links(last_reply)
    if phantoms:
        failures.append("回复中引用了硬盘上不存在的本地路径（疑似编造路径）: " + "、".join(phantoms))

    if DRIFT_SCRIPT and DRIFT_SCRIPT.is_file() and any(GUARDRAIL_TOUCH_RE.search(str(p)) for p in edited_paths):
        try:
            r = subprocess.run([sys.executable, str(DRIFT_SCRIPT)], capture_output=True, timeout=8)
            if r.returncode != 0:
                out = (r.stdout or b"").decode("utf-8", errors="replace").strip()
                fails = [l.strip() for l in out.splitlines() if "[FAIL]" in l]
                failures.append("护栏/规则连带一致性漂移: " + (" | ".join(fails[:2]) or "请运行 check-system-drift.py"))
        except Exception:
            pass

    if failures:
        reason = "[出门硬验收拦截] 检测到未闭环硬伤，请修复后再收工：\n- " + "\n- ".join(failures)
        return _emit(protocol, True, reason)

    return _emit(protocol, False)


if __name__ == "__main__":
    raise SystemExit(main())
