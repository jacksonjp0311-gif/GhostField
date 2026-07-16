[CmdletBinding()]
param(
    [string]$Python = "python",
    [switch]$SkipDev
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

Write-Host ""
Write-Host "  GHOSTFIELD · local spatial memory" -ForegroundColor Cyan
Write-Host "  Installing into $Root" -ForegroundColor DarkGray
Write-Host ""

& $Python -c "import sys; assert sys.version_info >= (3,11), 'Python 3.11+ is required'; print(sys.version)"
if ($LASTEXITCODE -ne 0) { throw "Python 3.11+ check failed." }

if (-not (Test-Path ".venv")) {
    & $Python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Virtual environment creation failed." }
}

$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
& $VenvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed." }

$Target = "."
if (-not $SkipDev) { $Target = ".[dev]" }
& $VenvPython -m pip install -e $Target
if ($LASTEXITCODE -ne 0) { throw "Ghostfield installation failed." }

& $VenvPython -m ghostfield init
if ($LASTEXITCODE -ne 0) { throw "Ghostfield initialization failed." }

Write-Host ""
Write-Host "Installation complete." -ForegroundColor Green
Write-Host "Launch the camera-free demo:" -ForegroundColor Gray
Write-Host "  .\Launch-Ghostfield.ps1 -Mode demo" -ForegroundColor White
Write-Host "Launch a webcam:" -ForegroundColor Gray
Write-Host "  .\Launch-Ghostfield.ps1 -Mode camera -CameraIndex 0" -ForegroundColor White
