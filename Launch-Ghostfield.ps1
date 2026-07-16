[CmdletBinding()]
param(
    [ValidateSet("demo", "camera", "video")]
    [string]$Mode = "demo",
    [int]$CameraIndex = 0,
    [string]$VideoPath = "",
    [int]$Port = 8765,
    [string]$Home = ""
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { throw "Run .\Install-Ghostfield.ps1 first." }

if ([string]::IsNullOrWhiteSpace($Home)) {
    if ($Mode -eq "demo") { $Home = ".ghostfield-demo" }
    if ($Mode -ne "demo") { $Home = ".ghostfield" }
}

if ($Mode -eq "demo") {
    & $Python -m ghostfield demo --home $Home --port $Port
}
if ($Mode -eq "camera") {
    & $Python -m ghostfield serve --home $Home --camera $CameraIndex --port $Port
}
if ($Mode -eq "video") {
    if ([string]::IsNullOrWhiteSpace($VideoPath)) { throw "-VideoPath is required in video mode." }
    & $Python -m ghostfield serve --home $Home --video $VideoPath --port $Port
}
