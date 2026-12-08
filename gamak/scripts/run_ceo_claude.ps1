param([switch]$VersionOnly, [switch]$InspectOnly)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$assistantsRoot = Split-Path -Parent $projectRoot

# Uzywamy binarki, nie skryptu claude.ps1 znajdowanego przez PowerShell.
$candidates = @(
    (Join-Path $env:APPDATA 'npm\node_modules\@anthropic-ai\claude-code\bin\claude.exe'),
    (Join-Path $env:USERPROFILE '.local\bin\claude.exe')
)
$nativeCommand = Get-Command claude.exe -CommandType Application -ErrorAction SilentlyContinue
if ($nativeCommand) { $candidates += $nativeCommand.Source }
$claudeExe = $candidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
if (-not $claudeExe) { throw 'Nie znaleziono claude.exe. Sprawdz instalacje Claude Code.' }
if (-not (Test-Path -LiteralPath (Join-Path $projectRoot 'dane\ceo.md'))) {
    throw 'Nie znaleziono kontekstu CEO: gamak\dane\ceo.md.'
}

if ($InspectOnly) {
    [pscustomobject]@{ Executable = $claudeExe; WorkingDirectory = $assistantsRoot; Prompt = '@gamak/dane/ceo.md' }
    return
}

# Tylko srodowisko nowego procesu. Serwer moze pamietac znaczniki starej sesji.
# Nie zmieniamy ustawien konta ani zadnego dzialajacego agenta.
foreach ($name in @(
    'CLAUDE_CODE_CHILD_SESSION', 'CLAUDE_CODE_SESSION_ID',
    'CLAUDE_CODE_BRIDGE_SESSION_ID', 'CLAUDE_CODE_MESSAGING_SOCKET',
    'CLAUDE_CODE_MESSAGING_TOKEN', 'CLAUDE_CODE_ENTRYPOINT', 'CLAUDECODE', 'CLAUDE_PID'
)) {
    [Environment]::SetEnvironmentVariable($name, $null, 'Process')
}

Set-Location -LiteralPath $assistantsRoot
if ($VersionOnly) {
    & $claudeExe --version
    if ($LASTEXITCODE -ne 0) { throw "Claude --version: kod $LASTEXITCODE" }
    Write-Output 'CEO_LAUNCH_PROBE_OK'
} else {
    & $claudeExe '@gamak/dane/ceo.md'
    if ($LASTEXITCODE -ne 0) { throw "Claude zakonczyl prace z kodem $LASTEXITCODE" }
}
