#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""通用版 AI 偷懒/翻车只读巡检脚本（适用于 Windows Antigravity 用户）

特点：
  - 零第三方依赖（仅 Python 标准库）。
  - 零隐私泄露：报告只记结构化元数据（类型 | 会话ID | 行号 | 命中规则），绝不把对话原文或命令参数落盘。
  - UTC 滚动 24 小时窗口 + 单文件错误隔离。
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path
from typing import Any

BRAIN_DIR = Path.home() / ".gemini" / "antigravity" / "brain"
DEFAULT_OUT_DIR = Path.home() / ".gemini" / "config" / "hooks" / "audit-reports"

COMPLAINT_RE = re.compile(
    r"(?:没按模板|没看模板|自己发挥|自我发挥|擅自跑|没给我看|偷懒|钻空子|别乱改|又改坏|又漏了|怎么又)",
    re.I,
)


def _parse_event_utc(row: dict[str, Any]) -> dt.datetime | None:
    for key in ("timestamp", "createdAt", "created_at", "time"):
        val = row.get(key)
        if isinstance(val, (int, float)) and val > 1_000_000_000:
            ts = val / 1000.0 if val > 10_000_000_000 else float(val)
            return dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc)
        if isinstance(val, str) and val.strip():
            s = val.strip().replace("Z", "+00:00")
            try:
                parsed = dt.datetime.fromisoformat(s)
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=dt.timezone.utc)
                return parsed.astimezone(dt.timezone.utc)
            except Exception:
                continue
    return None


def _scan_session(conv_id: str, tp: Path, cutoff_utc: dt.datetime) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    seen: set[str] = set()
    with tp.open("r", encoding="utf-8", errors="replace") as f:
        for line_no, raw in enumerate(f, 1):
            line = raw.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            if not isinstance(row, dict):
                continue
            ev_utc = _parse_event_utc(row)
            if ev_utc is not None and ev_utc < cutoff_utc:
                continue
            rtype = str(row.get("type") or row.get("event") or "").upper()
            if rtype == "USER_INPUT":
                content = str(row.get("content") or "")
                m = COMPLAINT_RE.search(content)
                if m:
                    key = f"complaint:{conv_id}:{line_no}"
                    if key not in seen:
                        seen.add(key)
                        findings.append({
                            "kind": "USER_COMPLAINT",
                            "conv": conv_id[:8],
                            "line": str(line_no),
                            "rule": f"keyword:{m.group(0)}",
                        })
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only daily audit for AI shortcut/complaint signals.")
    parser.add_argument("--hours", type=int, default=24, help="Rolling UTC lookback hours (default: 24)")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="Output directory for reports")
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    now_utc = dt.datetime.now(dt.timezone.utc)
    cutoff_utc = now_utc - dt.timedelta(hours=args.hours)
    cutoff_ts = cutoff_utc.timestamp()
    stamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not BRAIN_DIR.is_dir():
        print(f"[{stamp}] ERROR: Antigravity brain directory not found ({BRAIN_DIR})")
        return 2

    scanned = 0
    read_errors = 0
    findings: list[dict[str, str]] = []

    for d in BRAIN_DIR.iterdir():
        try:
            if not d.is_dir():
                continue
            tp = d / ".system_generated" / "logs" / "transcript.jsonl"
            if not tp.is_file() or tp.stat().st_mtime < cutoff_ts:
                continue
            scanned += 1
            findings.extend(_scan_session(d.name, tp, cutoff_utc))
        except Exception:
            read_errors += 1

    print(f"[{stamp}] scanned={scanned} (last {args.hours}h UTC) | findings={len(findings)} | read_errors={read_errors}")
    if findings:
        report = args.out_dir / f"ai-audit-{dt.datetime.now().strftime('%Y-%m-%d')}.md"
        lines = [
            f"# AI 协作巡检报告（{dt.datetime.now().strftime('%Y-%m-%d %H:%M')}）",
            "",
            f"- 扫描范围：最近 {args.hours} 小时活跃对话（共 {scanned} 个，读取异常 {read_errors} 个）",
            f"- 发现异常信号：**{len(findings)} 条**（仅记结构化定位，不含私密原文）",
            "",
            "| 类型 | 会话 | 行号 | 命中规则 |",
            "| :--- | :--- | :--- | :--- |",
        ]
        for x in findings:
            lines.append(f"| `{x['kind']}` | `{x['conv']}` | L{x['line']} | `{x['rule']}` |")
        report.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"Report written: {report}")
    elif read_errors == 0:
        print("Clean: 0 signals detected.")
    else:
        print(f"Incomplete scan: {read_errors} session(s) could not be read.")
    return 1 if read_errors > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
