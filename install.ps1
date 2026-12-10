<#
.SYNOPSIS
  Windows 三端通用护栏套件一键安装器（Antigravity / Codex / Claude Code）。
  特点：安装至独立子目录 guardrails-kit、无损原子修改 hooks.json、唯一备份绝不覆写原备份、UTF-8 BOM 安全。
#>
param(
  [switch]$AppendRulesOnly
)

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = "Stop"

$KitRoot = $PSScriptRoot
$HooksSrc = Join-Path $KitRoot "hooks"
$ScriptsSrc = Join-Path $KitRoot "scripts"
$SkillsSrc = Join-Path $KitRoot "skills"
$RuleTemplate = Join-Path $KitRoot "templates\GLOBAL_RULES.md"
$HomeDir = if ($env:USERPROFILE) { $env:USERPROFILE } else { [Environment]::GetFolderPath('UserProfile') }
$RunTag = (Get-Date -Format "yyyyMMdd-HHmmss") + "-" + ([Guid]::NewGuid().ToString("N").Substring(0, 6))

Write-Host "=== Agent Guardrails Kit (Windows 三端通用安装器) ===" -ForegroundColor Cyan

$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) {
  Write-Warning "未检测到 python 命令，请先安装 Python 3.10+ 并加入 PATH。"
  exit 2
}
& python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"
if ($LASTEXITCODE -ne 0) {
  Write-Warning "检测到 Python 版本低于 3.10，请升级到 Python 3.10+ 后重试。"
  exit 2
}
foreach ($req in @($RuleTemplate, (Join-Path $HooksSrc "anti_drift_hook_agy.py"), (Join-Path $HooksSrc "self_protect_hook.py"), (Join-Path $HooksSrc "stop_verify_gate.py"), (Join-Path $HooksSrc "dual_guard_evolve.py"), (Join-Path $HooksSrc "audit_ai_bypasses.py"))) {
  if (-not (Test-Path -LiteralPath $req)) {
    throw "缺少必需源文件: $req"
  }
}

function Backup-Unique([string]$path) {
  if (Test-Path -LiteralPath $path) {
    $bak = "$path.bak-$RunTag"
    Copy-Item -LiteralPath $path -Destination $bak -ErrorAction Stop
    Write-Host "  [已备份] $bak" -ForegroundColor DarkGray
  }
}

function Merge-GlobalRule([string]$targetFile) {
  $tplText = [System.IO.File]::ReadAllText($RuleTemplate, [System.Text.UTF8Encoding]::new($false, $true))
  $marker = "## 4. 社区最新高星铁律与 Prompt/Skill 深度跨构查杀"
  $parent = Split-Path -Parent $targetFile
  New-Item -ItemType Directory -Force -Path $parent | Out-Null

  if (-not (Test-Path -LiteralPath $targetFile)) {
    [System.IO.File]::WriteAllText($targetFile, $tplText, [System.Text.UTF8Encoding]::new($false))
    Write-Host "  [新建规则] $targetFile" -ForegroundColor Green
    return
  }

  try {
    $existing = [System.IO.File]::ReadAllText($targetFile, [System.Text.UTF8Encoding]::new($false, $true))
  } catch {
    Write-Warning "  [跳过] $targetFile 不是有效 UTF-8 编码，已保留原文件不动，请手动转换为 UTF-8 后重试。"
    return
  }

  if ($existing.Contains($marker)) {
    Write-Host "  [跳过] $targetFile 已包含本套全局铁律" -ForegroundColor Yellow
    return
  }

  Backup-Unique $targetFile
  $merged = $existing.TrimEnd() + "`r`n`r`n---`r`n`r`n" + $tplText.TrimStart()
  $tmp = "$targetFile.tmp-$RunTag"
  [System.IO.File]::WriteAllText($tmp, $merged, [System.Text.UTF8Encoding]::new($false))
  Move-Item -LiteralPath $tmp -Destination $targetFile -Force
  Write-Host "  [已追加规则] $targetFile（保留了你原有的全部内容）" -ForegroundColor Green
}

# 1. Antigravity
$agyCfg = Join-Path $HomeDir ".gemini\config"
if (Test-Path -LiteralPath $agyCfg) {
  Write-Host "`n[1/3] 检测到 Antigravity ($agyCfg)" -ForegroundColor Cyan
  $agyKitDir = Join-Path $agyCfg "hooks\guardrails-kit"
  New-Item -ItemType Directory -Force -Path $agyKitDir | Out-Null

  if (-not $AppendRulesOnly) {
    $hooksJsonPath = Join-Path $agyCfg "hooks.json"
    if (Test-Path -LiteralPath $hooksJsonPath) {
      & python -X utf8 -c "import json,sys; d=json.loads(open(sys.argv[1],encoding='utf-8-sig').read()); assert isinstance(d,dict)" $hooksJsonPath
      if ($LASTEXITCODE -ne 0) { throw "现有 hooks.json 不是合法 JSON 对象，已中止安装，未改动任何文件。" }
    }
    Backup-Unique $hooksJsonPath

    Copy-Item -LiteralPath (Join-Path $HooksSrc "anti_drift_hook_agy.py") -Destination (Join-Path $agyKitDir "anti_drift_hook.py") -Force
    Copy-Item -LiteralPath (Join-Path $HooksSrc "self_protect_hook.py") -Destination (Join-Path $agyKitDir "self_protect_hook.py") -Force
    Copy-Item -LiteralPath (Join-Path $HooksSrc "stop_verify_gate.py") -Destination (Join-Path $agyKitDir "stop_verify_gate.py") -Force
    Copy-Item -LiteralPath (Join-Path $HooksSrc "dual_guard_evolve.py") -Destination (Join-Path $agyKitDir "dual_guard_evolve.py") -Force
    Copy-Item -LiteralPath (Join-Path $HooksSrc "audit_ai_bypasses.py") -Destination (Join-Path $agyKitDir "audit_ai_bypasses.py") -Force
    $blindSrc = Join-Path $ScriptsSrc "blind-review.py"
    if (Test-Path -LiteralPath $blindSrc) {
      Copy-Item -LiteralPath $blindSrc -Destination (Join-Path $agyKitDir "blind-review.py") -Force
    }

    $rulesDst = Join-Path $agyKitDir "dual_guard_rules.json"
    if (-not (Test-Path -LiteralPath $rulesDst)) {
      Copy-Item -LiteralPath (Join-Path $HooksSrc "dual_guard_rules.json") -Destination $rulesDst -Force
    } else {
      Write-Host "  [保留] 已保留你现有的个人口癖词表 dual_guard_rules.json" -ForegroundColor Yellow
    }

    $pyMerge = @'
import json, os, sys, tempfile
from pathlib import Path

hooks_path = Path(sys.argv[1])
anti_path = sys.argv[2]
prot_path = sys.argv[3]
stop_path = sys.argv[4]
key = "agent-guardrails-kit"

if hooks_path.is_file():
    data = json.loads(hooks_path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("hooks.json root must be an object")
else:
    data = {}

data[key] = {
    "enabled": True,
    "PreInvocation": [
        {"type": "command", "command": f'python -X utf8 "{anti_path}"', "timeout": 5}
    ],
    "PreToolUse": [
        {
            "matcher": "*",
            "hooks": [
                {"type": "command", "command": f'python -X utf8 "{prot_path}"', "timeout": 5}
            ]
        }
    ],
    "Stop": [
        {"type": "command", "command": f'python -X utf8 "{stop_path}"', "timeout": 12}
    ]
}

hooks_path.parent.mkdir(parents=True, exist_ok=True)
fd, tmp_name = tempfile.mkstemp(dir=str(hooks_path.parent), suffix=".tmp")
try:
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp_name, hooks_path)
finally:
    if os.path.exists(tmp_name):
        os.unlink(tmp_name)
print("OK")
'@
    $antiPath = Join-Path $agyKitDir "anti_drift_hook.py"
    $protPath = Join-Path $agyKitDir "self_protect_hook.py"
    $stopPath = Join-Path $agyKitDir "stop_verify_gate.py"
    $pyMerge | & python -X utf8 - $hooksJsonPath $antiPath $protPath $stopPath
    if ($LASTEXITCODE -ne 0) { throw "无损写入 hooks.json 失败，原文件已保留备份。" }
    Write-Host "  [已启用钩子] $hooksJsonPath (独立键: agent-guardrails-kit)" -ForegroundColor Green
  }

  Merge-GlobalRule (Join-Path $agyCfg "AGENTS.md")
} else {
  Write-Host "`n[1/3] 未检测到 Antigravity，跳过" -ForegroundColor DarkGray
}

# 2. Codex
$codexDir = Join-Path $HomeDir ".codex"
if (Test-Path -LiteralPath $codexDir) {
  Write-Host "`n[2/3] 检测到 Codex ($codexDir)" -ForegroundColor Cyan
  $codexKitDir = Join-Path $codexDir "hooks\guardrails-kit"
  New-Item -ItemType Directory -Force -Path $codexKitDir | Out-Null

  if (-not $AppendRulesOnly) {
    Copy-Item -LiteralPath (Join-Path $HooksSrc "anti_drift_hook_codex.py") -Destination (Join-Path $codexKitDir "anti_drift_hook.py") -Force
    Copy-Item -LiteralPath (Join-Path $HooksSrc "dual_guard_evolve.py") -Destination (Join-Path $codexKitDir "dual_guard_evolve.py") -Force
    $rulesDst = Join-Path $codexKitDir "dual_guard_rules.json"
    if (-not (Test-Path -LiteralPath $rulesDst)) {
      Copy-Item -LiteralPath (Join-Path $HooksSrc "dual_guard_rules.json") -Destination $rulesDst -Force
    }
    Write-Host "  [已安装 Codex 钩子] $codexKitDir（请在 Codex hooks 配置中启用 UserPromptSubmit 指向该目录下的 anti_drift_hook.py）" -ForegroundColor Green
  }
  Merge-GlobalRule (Join-Path $codexDir "AGENTS.md")
} else {
  Write-Host "`n[2/3] 未检测到 Codex，跳过" -ForegroundColor DarkGray
}

# 3. Claude Code
$claudeDir = Join-Path $HomeDir ".claude"
if (Test-Path -LiteralPath $claudeDir) {
  Write-Host "`n[3/3] 检测到 Claude Code ($claudeDir)" -ForegroundColor Cyan
  Merge-GlobalRule (Join-Path $claudeDir "CLAUDE.md")
} else {
  Write-Host "`n[3/3] 未检测到 Claude Code，跳过" -ForegroundColor DarkGray
}

# 4. 通用全局清场技能 (clean-handoff)
$cleanSkillSrc = Join-Path $SkillsSrc "clean-handoff\SKILL.md"
if (-not $AppendRulesOnly -and (Test-Path -LiteralPath $cleanSkillSrc)) {
  $cleanSkillDir = Join-Path $HomeDir ".agents\skills\clean-handoff"
  $cleanSkillDst = Join-Path $cleanSkillDir "SKILL.md"
  New-Item -ItemType Directory -Force -Path $cleanSkillDir | Out-Null
  Backup-Unique $cleanSkillDst
  Copy-Item -LiteralPath $cleanSkillSrc -Destination $cleanSkillDst -Force
  Write-Host "`n[附加技能] 已安装全局清场交接技能 -> $cleanSkillDst" -ForegroundColor Green
}

Write-Host "`n安装完成！客户端生效说明：" -ForegroundColor Green
Write-Host "  - Antigravity：已注册 PreInvocation / PreToolUse / Stop 钩子与全局铁律，重启客户端即生效。" -ForegroundColor Gray
Write-Host "  - Codex：已复制钩子文件并追加全局铁律，需在 Codex 设置中手动启用 UserPromptSubmit 指向 anti_drift_hook.py。" -ForegroundColor Gray
Write-Host "  - Claude Code：已追加全局铁律至 CLAUDE.md。" -ForegroundColor Gray
Write-Host "进阶：用满 1 周后可运行 python `"$HomeDir\.gemini\config\hooks\guardrails-kit\dual_guard_evolve.py`" --propose 自动学习你的口癖！" -ForegroundColor Cyan
