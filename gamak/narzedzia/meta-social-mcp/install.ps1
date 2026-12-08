$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Venv = Join-Path $Root ".venv"
$Python = Join-Path $Venv "Scripts\python.exe"

function Invoke-Checked {
    param(
        [Parameter(Mandatory = $true)]
        [scriptblock]$Command,
        [Parameter(Mandatory = $true)]
        [string]$FailureMessage
    )

    & $Command
    if ($LASTEXITCODE -ne 0) {
        throw $FailureMessage
    }
}

if (-not (Test-Path -LiteralPath $Python)) {
    Invoke-Checked { python -m venv $Venv } "Failed to create the Python virtual environment."
}

Invoke-Checked {
    & $Python -m pip install -r (Join-Path $Root "requirements.txt")
} "Failed to install Meta Social MCP dependencies."

Invoke-Checked {
    & $Python -m unittest discover -s (Join-Path $Root "tests") -v
} "Meta Social MCP tests failed."

Write-Host "META SOCIAL MCP: installation and local tests completed."
