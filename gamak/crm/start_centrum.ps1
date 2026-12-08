param([switch]$Restart)
$ErrorActionPreference = 'Stop'
$base = $PSScriptRoot
$url = 'http://127.0.0.1:8011'
$health = $null
try { $health = Invoke-RestMethod "$url/api/health" -TimeoutSec 2 } catch { }
if ($health -and $health.mode -eq 'local_pilot') {
    if ($Restart) {
        if ($health.syncing) { throw 'Pobieranie poczty trwa. Poczekaj przed restartem.' }
        $existing = Get-CimInstance Win32_Process -Filter "ProcessId = $($health.pid)"
        $expected = Join-Path $base 'centrum_server.py'
        if (-not $existing -or -not $existing.CommandLine.Contains($expected)) {
            throw 'Nie potwierdzono sciezki procesu CRM. Nie zatrzymano procesu.'
        }
        Stop-Process -Id $health.pid -ErrorAction Stop
        Start-Sleep -Milliseconds 500
    } else {
    Write-Output "Centrum GAMAK dziala: $url"
    exit 0
    }
}
if (Get-NetTCPConnection -LocalPort 8011 -State Listen -ErrorAction SilentlyContinue) {
    throw 'Port 8011 jest zajety przez inny program. Nie zatrzymano tego programu.'
}
if (-not (Test-Path -LiteralPath (Join-Path $base 'data/pilot.json'))) {
    throw 'Brak danych pilotazu. Najpierw wykonaj build_pilot.py.'
}
$python = (Get-Command python).Source
$process = Start-Process -FilePath $python -ArgumentList @('-B', '-X', 'utf8', ('"' + (Join-Path $base 'centrum_server.py') + '"')) -WorkingDirectory $base -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $base 'data/server.log') -RedirectStandardError (Join-Path $base 'data/server-error.log')
for ($attempt = 0; $attempt -lt 20; $attempt++) {
    Start-Sleep -Milliseconds 300
    try {
        $health = Invoke-RestMethod "$url/api/health" -TimeoutSec 1
        if ($health.mode -eq 'local_pilot' -and $health.pid -eq $process.Id) {
            Write-Output "Centrum GAMAK uruchomione: $url"
            exit 0
        }
    } catch { }
    if ($process.HasExited) { throw 'Serwer zakonczyl prace. Sprawdz data/server-error.log.' }
}
throw 'Nie uzyskano potwierdzenia uruchomienia. Sprawdz data/server-error.log.'
