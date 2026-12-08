param([switch]$VersionOnly, [switch]$InspectOnly)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$assistantsRoot = Split-Path -Parent $projectRoot
$runner = Join-Path $PSScriptRoot 'run_ceo_claude.ps1'
$runtime = & $runner -InspectOnly
$powerShellExe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'

# EncodedCommand zachowuje sciezki ze spacjami i polskimi znakami w cmd i PS.
# Ladunek zawiera tylko sciezke lokalnego skryptu, nigdy dane uwierzytelniajace.
$commandText = "& '" + $runner.Replace("'", "''") + "'"
if ($VersionOnly) { $commandText += ' -VersionOnly' }
$encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($commandText))
$shellArguments = "-NoLogo -NoProfile -NoExit -ExecutionPolicy Bypass -EncodedCommand $encoded"
# Nazwa systemowej powloki dziala jednakowo w obu powlokach panelu.
$paneCommand = "powershell.exe $shellArguments"

$herdrExe = @(
    (Join-Path $env:LOCALAPPDATA 'Programs\Herdr\bin\herdr.exe'),
    (Join-Path $env:USERPROFILE '.herdr\bin\herdr.exe')
) | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
if (-not $herdrExe) {
    $installed = Get-Command herdr.exe -CommandType Application -ErrorAction SilentlyContinue
    if ($installed) { $herdrExe = $installed.Source }
}

if ($InspectOnly) {
    [pscustomobject]@{
        Executable = $runtime.Executable
        WorkingDirectory = $assistantsRoot
        Herdr = $herdrExe
        AlwaysNewWorkspace = $true
        Focus = $false
        PaneCommand = $paneCommand
    } | ConvertTo-Json -Compress
    return
}

function Invoke-HerdrCommand([string[]]$Arguments) {
    $response = & $herdrExe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Herdr: blad polecenia $($Arguments[0]) $($Arguments[1])" }
    if ($response) { return (($response | Out-String) | ConvertFrom-Json) }
}

function Test-HerdrServerReady {
    if (-not $herdrExe) { return $false }
    try {
        $server = Invoke-HerdrCommand @('status', 'server', '--json')
        return ($server.running -eq $true -and $server.compatible -eq $true)
    } catch { return $false }
}

# Okno panelu Herdr: serwer ma w linii polecen "server", okno panelu nie ma argumentu.
# Bez tego sprawdzenia karta CEO powstaje w niewidocznym serwerze (tak jak u innych asystentow).
function Test-HerdrPanelOpen {
    try {
        $ui = @(Get-CimInstance Win32_Process -Filter "Name='herdr.exe'" -ErrorAction Stop |
                Where-Object { $_.CommandLine -notmatch '\sserver\s*$' })
        return ($ui.Count -gt 0)
    } catch { return $true }
}

# Ta sama zasada co w herdr-dispatch.ps1 dla pozostalych asystentow:
# gdy serwer Herdr nie dziala albo panel jest zamkniety, najpierw otwieramy panel
# i czekamy, az serwer wstanie. Osobne okno to ostatecznosc, nie pierwszy wybor.
# Incydent 27.09.2026: serwer byl wylaczony, CEO wyladowal w zminimalizowanym oknie PowerShell.
$panelStarter = Join-Path $assistantsRoot 'launchers\herdr-start.bat'
$serverReady = Test-HerdrServerReady
if ($herdrExe -and (Test-Path -LiteralPath $panelStarter) -and (-not $serverReady -or -not (Test-HerdrPanelOpen))) {
    Write-Host 'Panel Herdr byl zamkniety - otwieram go i czekam na serwer.'
    Start-Process -FilePath $panelStarter -WorkingDirectory $assistantsRoot
    $deadline = [DateTime]::UtcNow.AddSeconds(20)
    do {
        Start-Sleep -Milliseconds 500
        $serverReady = Test-HerdrServerReady
    } while (-not $serverReady -and [DateTime]::UtcNow -lt $deadline)
}

if (-not $serverReady) {
    # Ostatecznosc: interaktywne okno z tym samym runnerem. Okno NORMALNE (nie zminimalizowane),
    # zeby bylo widac, gdzie wyladowal CEO. Tytul mowi wprost, ze to okno awaryjne.
    Write-Host 'Herdr niedostepny - otwieram CEO w osobnym oknie PowerShell.'
    $process = Start-Process -FilePath $powerShellExe -ArgumentList $shellArguments -WorkingDirectory $assistantsRoot -WindowStyle Normal -PassThru
    [pscustomobject]@{ type = 'own_window'; process_id = $process.Id; minimized = $false } | ConvertTo-Json -Compress
    return
}

$suffix = (Get-Date -Format 'HHmmss') + '-' + [Guid]::NewGuid().ToString('N').Substring(0, 4)
$label = 'claude-gamak-ceo-' + $suffix
if ($VersionOnly) { $label = 'test-ceo-' + $suffix }
$create = Invoke-HerdrCommand @('workspace', 'create', '--cwd', $assistantsRoot, '--label', $label, '--no-focus')
$paneId = $create.result.root_pane.pane_id
if ([string]::IsNullOrWhiteSpace($paneId)) { throw 'Herdr nie zwrocil pane_id nowej karty.' }

# Nie uzywamy agent start: w PowerShell startowal wrapper jako aplikacje Win32.
# Runner uruchamia claude.exe operatorem &, a nie Start-Process -FilePath claude.
$null = Invoke-HerdrCommand @('pane', 'run', $paneId, $paneCommand)
[pscustomobject]@{
    type = 'workspace_started'
    workspace_id = $create.result.workspace.workspace_id
    pane_id = $paneId
    label = $label
    focus = $false
    version_probe = [bool]$VersionOnly
} | ConvertTo-Json -Compress
