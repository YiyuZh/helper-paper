param(
    # Where to install: codex (~/.codex/skills), claude (~/.claude/skills), agents (~/.agents/skills), or all.
    # Several targets: -Target codex,claude (also works through `powershell -File`, where it arrives as one string).
    [string[]]$Target = @("codex", "claude"),
    # Install into this skills folder instead (overrides -Target).
    [string]$SkillsDir,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$Source = Join-Path $PSScriptRoot "helper-paper"
if (-not (Test-Path -LiteralPath (Join-Path $Source "SKILL.md"))) { throw "SKILL.md not found under $Source" }

$roots = @()
if ($SkillsDir) {
    $roots += $SkillsDir
} else {
    $map = @{ codex = ".codex\skills"; claude = ".claude\skills"; agents = ".agents\skills" }
    $names = @($Target | ForEach-Object { $_ -split "," } | ForEach-Object { $_.Trim().ToLower() } | Where-Object { $_ })
    foreach ($name in $names) {
        if (-not ($map.ContainsKey($name) -or $name -eq "all")) { throw "Unknown -Target '$name'; use codex, claude, agents or all" }
    }
    if ($names -contains "all") { $names = @("codex", "claude", "agents") }
    foreach ($name in $names) { $roots += (Join-Path $env:USERPROFILE $map[$name]) }
}

foreach ($root in $roots) {
    $dest = Join-Path $root "helper-paper"
    $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
    if ($DryRun) { Write-Host "[DryRun] would install to $dest"; continue }
    New-Item -ItemType Directory -Force -Path $root | Out-Null
    $localConfig = $null
    if (Test-Path -LiteralPath $dest) {
        $old = Join-Path $dest "config.local.json"
        if (Test-Path -LiteralPath $old) { $localConfig = Get-Content -LiteralPath $old -Raw -Encoding UTF8 }
        # Backups live outside the skills folder: a copy with its own SKILL.md there would load as a second skill.
        $backupRoot = Join-Path $env:USERPROFILE ".helper-paper-backups"
        New-Item -ItemType Directory -Force -Path $backupRoot | Out-Null
        $backup = Join-Path $backupRoot ("{0}-{1}" -f (Split-Path -Leaf (Split-Path -Parent $root)), $stamp)
        Move-Item -LiteralPath $dest -Destination $backup
        Write-Host "[OK] previous version kept at $backup"
    }
    Copy-Item -LiteralPath $Source -Destination $dest -Recurse
    Get-ChildItem -LiteralPath $dest -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
    $evals = Join-Path $dest "evals"
    if (Test-Path -LiteralPath $evals) { Remove-Item -LiteralPath $evals -Recurse -Force }  # test cases stay in the repo
    if ($localConfig) {
        [System.IO.File]::WriteAllText((Join-Path $dest "config.local.json"), $localConfig, [System.Text.UTF8Encoding]::new($false))
        Write-Host "[OK] kept your config.local.json"
    }
    Write-Host "[OK] installed helper-paper to $dest"
}

if (-not $DryRun) {
    Write-Host ""
    Write-Host "Next:"
    Write-Host "  1. Copy helper-paper\config.example.json to config.local.json in the installed folder and fill research_question."
    Write-Host "  2. python <installed>\scripts\init_paper_vault.py --root <your vault>\paper   (or point HELPER_PAPER_VAULT_ROOT at an existing one)"
    Write-Host "  3. In Codex or Claude Code, say: start my day"
}
