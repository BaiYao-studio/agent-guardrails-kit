<#
.SYNOPSIS
  停用并无损移除 Agent Guardrails Kit 在 Antigravity hooks.json 中的独立钩子注册。
  注意：不会擅自覆盖你修改过的 AGENTS.md / CLAUDE.md；如需清理规则块，请按提示手动删去对应章节或使用备份。
#>
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = "Stop"

$hooksJson = Join-Path $env:USERPROFILE ".gemini\config\hooks.json"
if (Test-Path -LiteralPath $hooksJson) {
  $pyRemove = @'
import json, os, sys, tempfile
from pathlib import Path

p = Path(sys.argv[1])
data = json.loads(p.read_text(encoding="utf-8-sig"))
if not isinstance(data, dict):
    print("ERROR: hooks.json root must be a JSON object", file=sys.stderr)
    sys.exit(2)
if "agent-guardrails-kit" in data:
    del data["agent-guardrails-kit"]
    fd, tmp_name = tempfile.mkstemp(dir=str(p.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp_name, p)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
    print("REMOVED")
else:
    print("NOT_FOUND")
'@
  $res = $pyRemove | & python -X utf8 - $hooksJson
  if ($LASTEXITCODE -ne 0) {
    Write-Error "移除 hooks.json 失败（退出码 $LASTEXITCODE），原注册可能仍在生效，请检查 $hooksJson。"
    exit 1
  }
  if ($res -eq "REMOVED") {
    Write-Host "[已无损移除] Antigravity hooks.json 中的 agent-guardrails-kit 注册（其余钩子完整保留）" -ForegroundColor Green
  } else {
    Write-Host "[跳过] hooks.json 中未注册 agent-guardrails-kit" -ForegroundColor Yellow
  }
}
Write-Host "说明：全局规则文件（AGENTS.md / CLAUDE.md）未自动覆盖，以免丢掉你后续的个人修改；如需移除规则，请手动删除其中的“AI 协作全局铁律（通用版）”段落。" -ForegroundColor Cyan
