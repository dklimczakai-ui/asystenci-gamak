param([ValidateSet('Start','Stop','Status')][string]$Action = 'Start', [switch]$EnableApi)
$ErrorActionPreference = 'Stop'
$observerFile = Join-Path $PSScriptRoot 'observer.py'
$healthFile = Join-Path $PSScriptRoot 'state\health.json'
$running = @(Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^python(w)?\.exe$' -and $_.CommandLine -and $_.CommandLine.Contains($observerFile) })
if ($Action -eq 'Status') {
    if (Test-Path -LiteralPath $healthFile) {
        $health = Get-Content -LiteralPath $healthFile -Raw | ConvertFrom-Json
        $age = ([DateTimeOffset]::UtcNow - [DateTimeOffset]::Parse($health.updated_at)).TotalSeconds
        [pscustomobject]@{ Running = ($running.Count -gt 0); Status = $health.status; AgeSeconds = [math]::Round($age); Fresh = ($age -lt 120); ApiEnabled = $health.api_enabled; OrdersEnabled = $health.orders_enabled } | Format-List
    } else { Write-Output 'Observer has not started.' }
    exit 0
}
if ($Action -eq 'Stop') {
    foreach ($process in $running) { Stop-Process -Id $process.ProcessId }
    Write-Output 'Observer stopped; scanner is independent.'
    exit 0
}
if ($running.Count -gt 0) {
    $modeMatches = @($running | Where-Object { $_.CommandLine.Contains('--enable-api') -eq $EnableApi.IsPresent })
    if ($modeMatches.Count -gt 0) { Write-Output 'Observer already running.'; exit 0 }
    foreach ($process in $running) { Stop-Process -Id $process.ProcessId }
    Start-Sleep -Seconds 1
}
$stateDir = Join-Path $PSScriptRoot 'state'
New-Item -ItemType Directory -Path $stateDir -Force | Out-Null
$pythonPath = (Get-Command python.exe).Source
$argumentList = '-B -u -X utf8 "' + $observerFile + '"'
if ($EnableApi) { $argumentList += ' --enable-api' }
$started = Start-Process -FilePath $pythonPath -ArgumentList $argumentList -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $stateDir 'observer.log') -RedirectStandardError (Join-Path $stateDir 'observer-error.log') -PassThru
Write-Output ('Observer started. PID: ' + $started.Id)
