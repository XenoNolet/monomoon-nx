# Build a branded MONOMOON NRO from a Godot Switch release-template ELF.
#
# The NRO embeds only the runtime, metadata, icon and RomFS configuration. Game
# data remains an external MONOMOON.pck supplied and patched by the player.
#
# Example:
#   powershell -ExecutionPolicy Bypass -File tools\build_nro.ps1 `
#     -Elf C:\path\to\switch_exporter\templates\release

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$Elf,
    [string]$Output = "",
    [string]$Title = "MONOMOON",
    [string]$Author = "unofficial Switch port",
    [string]$Version = "1.0.0"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Tools = Join-Path $Root "tools"
$Assets = Join-Path $Root "assets"
$Romfs = Join-Path $Root "romfs"
$Elf2Nro = Join-Path $Tools "elf2nro.exe"
$NacpTool = Join-Path $Tools "nacptool.exe"
$Icon = Join-Path $Assets "icon.jpg"
$Splash = Join-Path $Romfs "applet_splash.rgba.z"
$Nacp = Join-Path $env:TEMP "monomoon-control.nacp"

if ([string]::IsNullOrWhiteSpace($Output)) {
    $Output = Join-Path $Root "MONOMOON.nro"
}

foreach ($file in @($Elf, $Elf2Nro, $NacpTool, $Icon, $Splash)) {
    if (-not (Test-Path -LiteralPath $file)) { throw "missing build input: $file" }
}

& $NacpTool --create $Title $Author $Version $Nacp
if ($LASTEXITCODE -ne 0) { throw "nacptool failed" }

New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Output) | Out-Null
& $Elf2Nro $Elf $Output "--icon=$Icon" "--nacp=$Nacp" "--romfsdir=$Romfs"
if ($LASTEXITCODE -ne 0) { throw "elf2nro failed" }

$info = Get-Item -LiteralPath $Output
Write-Host ("built {0} ({1:N0} bytes)" -f $info.FullName, $info.Length)
Write-Host "place a patched MONOMOON.pck beside the NRO on the SD card"
