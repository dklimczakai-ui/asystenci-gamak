param([string]$Dispatcher = (Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) 'launchers\herdr-dispatch.ps1'))
$ErrorActionPreference = 'Stop'
$herdrExe = Join-Path $env:LOCALAPPDATA 'Programs\Herdr\bin\herdr.exe'
$psExe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$created = @()
function Read-Workspaces {
    $raw = & $herdrExe workspace list
    if ($LASTEXITCODE -ne 0) { throw 'Nie mozna odczytac kart Herdr.' }
    return @(($raw | ConvertFrom-Json).result.workspaces)
}
$before = Read-Workspaces
$focusedBefore = @($before | Where-Object focused | Select-Object -ExpandProperty workspace_id)
try {
    foreach ($mode in @('codex','claude')) {
        foreach ($key in @('gamak-cto','bizneszai-cto')) {
            foreach ($attempt in 1,2) {
                $raw = & $psExe -NoProfile -ExecutionPolicy Bypass -File $Dispatcher -Mode $mode -Key $key -CtoVersionProbe
                if ($LASTEXITCODE -ne 0) { throw 'Dispatcher nie uruchomil sondy.' }
                $result = ($raw | Out-String) | ConvertFrom-Json
                if ($result.label -notlike 'test-cto-*' -or -not $result.pane_id -or -not $result.workspace_id) { throw 'Niepoprawna karta testowa.' }
                $created += $result
                $deadline = [DateTime]::UtcNow.AddSeconds(20)
                do {
                    $screen = (& $herdrExe pane read $result.pane_id --source recent-unwrapped --lines 35 --format text | Out-String)
                    if ($LASTEXITCODE -ne 0) { throw 'Karta testowa zniknela.' }
                    $ready = $screen.Contains("CTO_LAUNCH_PROBE_OK $mode $key") -and $screen.Contains($result.cwd)
                    if (-not $ready) { Start-Sleep -Milliseconds 200 }
                } while (-not $ready -and [DateTime]::UtcNow -lt $deadline)
                if (-not $ready) { throw "CLI nie wystartowal w odpowiednim katalogu: $mode / $key" }
                Write-Output "OK $mode / $key / start $attempt / $($result.workspace_id)"
            }
        }
    }
    if (@($created.workspace_id | Select-Object -Unique).Count -ne 8) { throw 'Karty nie sa unikalne.' }
    $after = Read-Workspaces
    foreach ($item in $before) {
        if ($item.workspace_id -notin $after.workspace_id) { throw 'Dotychczasowa karta zostala zamknieta.' }
    }
    $focusedAfter = @($after | Where-Object focused | Select-Object -ExpandProperty workspace_id)
    if (@($focusedAfter | Where-Object { $_ -in $created.workspace_id }).Count -gt 0) { throw 'Sonda przejela fokus.' }
    if (($focusedBefore -join ',') -ne ($focusedAfter -join ',')) { Write-Output 'INFO: aktywna karta uzytkownika zmienila sie podczas testu; zadna sonda nie jest aktywna.' }
    Write-Output 'OK: 8 osobnych kart, poprawne katalogi, CLI dziala, stare sesje zachowane.'
} finally {
    foreach ($item in $created) {
        $current = Read-Workspaces | Where-Object workspace_id -eq $item.workspace_id
        if ($current -and $current.label -eq $item.label -and $current.label -like 'test-cto-*') {
            $null = & $herdrExe workspace close $item.workspace_id
        }
    }
}
