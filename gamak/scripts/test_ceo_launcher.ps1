# Test integracyjny: dwa starty --version, bez uruchamiania zadan AI.
# Usuwa tylko wlasne karty test-ceo-*. Nie przelacza widoku uzytkownika.
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$assistantsRoot = Split-Path -Parent $projectRoot
$dispatcher = Join-Path $assistantsRoot 'launchers\herdr-dispatch.ps1'
$herdrExe = Join-Path $env:LOCALAPPDATA 'Programs\Herdr\bin\herdr.exe'
$powerShellExe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$created = @()
$originalPath = $env:PATH
$originalChildMarker = $env:CLAUDE_CODE_CHILD_SESSION

function Read-Workspaces {
    $raw = & $herdrExe workspace list
    if ($LASTEXITCODE -ne 0) { throw 'Nie mozna odczytac kart Herdr.' }
    return @(($raw | ConvertFrom-Json).result.workspaces)
}

try {
    $dashboard = Get-Content -LiteralPath (Join-Path $assistantsRoot 'dashboard.html') -Raw -Encoding UTF8
    if ($dashboard -notmatch 'data-target="gamak-ceo"' -or $dashboard -notmatch "btn.href = mode \+ '://' \+ target") {
        throw 'Przycisk CEO lub mapowanie protokolu w dashboardzie zmienily sie.'
    }
    $handler = (Get-ItemProperty -LiteralPath 'Registry::HKEY_CLASSES_ROOT\claude\shell\open\command').'(default)'
    $expectedHandler = '"' + (Join-Path $assistantsRoot 'launchers\claude-dispatch.bat') + '" "%1"'
    if ($handler -ne $expectedHandler) { throw 'Protokol claude:// prowadzi do innego dispatchera.' }
    $before = Read-Workspaces
    $focusedBefore = @($before | Where-Object focused | Select-Object -ExpandProperty workspace_id)

    foreach ($run in 1, 2) {
        # Odtwarza stare PATH przegladarki oraz znacznik odziedziczony po serwerze.
        $env:PATH = (Join-Path $env:SystemRoot 'System32') + ';' + (Split-Path -Parent $powerShellExe)
        $env:CLAUDE_CODE_CHILD_SESSION = 'test-inherited-marker'
        $raw = & $powerShellExe -NoProfile -ExecutionPolicy Bypass -File $dispatcher -Mode claude -Key gamak-ceo -CeoVersionProbe
        if ($LASTEXITCODE -ne 0) { throw "Dispatcher nie uruchomil testu $run." }
        $result = ($raw | Out-String) | ConvertFrom-Json
        if ($result.type -ne 'workspace_started' -or $result.label -notlike 'test-ceo-*') {
            throw 'Test nie utworzyl oczekiwanej karty Herdr.'
        }
        $created += $result
        $deadline = [DateTime]::UtcNow.AddSeconds(15)
        $ready = $false
        do {
            $screen = (& $herdrExe pane read $result.pane_id --source recent-unwrapped --lines 60 --format text | Out-String)
            if ($LASTEXITCODE -ne 0) { throw 'Karta testowa zniknela.' }
            $ready = $screen.Contains('CEO_LAUNCH_PROBE_OK')
            if (-not $ready) { Start-Sleep -Milliseconds 250 }
        } while (-not $ready -and [DateTime]::UtcNow -lt $deadline)
        if (-not $ready) { throw 'Claude --version nie wystartowal w ciagu 15 sekund.' }
        Write-Output "OK $run`: dashboard -> protokol -> dispatcher -> nowa karta -> claude.exe --version; stare PATH."
    }
    if ($created[0].workspace_id -eq $created[1].workspace_id) { throw 'Drugie uruchomienie uzylo tej samej karty.' }
    $after = Read-Workspaces
    foreach ($item in $before) {
        if ($item.workspace_id -notin $after.workspace_id) { throw 'Jedna z dotychczasowych kart zniknela podczas testu.' }
    }
    $focusedAfter = @($after | Where-Object focused | Select-Object -ExpandProperty workspace_id)
    if (($focusedBefore -join ',') -ne ($focusedAfter -join ',')) {
        throw 'Widok zmienil sie podczas testu; sprawdz, czy uzytkownik przelaczyl karte.'
    }
    Write-Output 'OK: dwie rozne karty, dotychczasowe sesje zachowane, fokus bez zmian.'
} finally {
    $env:PATH = $originalPath
    $env:CLAUDE_CODE_CHILD_SESSION = $originalChildMarker
    foreach ($testWorkspace in $created) {
        $current = Read-Workspaces | Where-Object { $_.workspace_id -eq $testWorkspace.workspace_id }
        if ($current -and $current.label -eq $testWorkspace.label -and $current.label -like 'test-ceo-*') {
            $null = & $herdrExe workspace close $testWorkspace.workspace_id
        }
    }
}
