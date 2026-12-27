param(
    [switch]$WipeUserdata,
    [string]$FastbootExe = ""
)

$ErrorActionPreference = "Continue"
$RelDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Split-Path -Parent $RelDir

function Resolve-Fastboot([string]$Explicit) {
    if ($Explicit -and (Test-Path $Explicit)) { return $Explicit }
    $cmd = Get-Command "fastboot.exe" -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    foreach ($cand in @(
        (Join-Path $RepoRoot "platform-tools\fastboot.exe"),
        (Join-Path $env:LOCALAPPDATA "Android\Sdk\platform-tools\fastboot.exe"),
        (Join-Path $env:USERPROFILE "Downloads\STB\platform-tools\fastboot.exe"),
        (Join-Path $env:USERPROFILE "Downloads\platform-tools\fastboot.exe")
    )) {
        if (Test-Path $cand) { return $cand }
    }
    throw "fastboot.exe not found"
}

$fb = Resolve-Fastboot $FastbootExe
$required = @("vbmeta.img", "logo_custom.img", "odm_ext_custom.img", "boot.img", "super_custom.img")
foreach ($f in $required) {
    if (-not (Test-Path (Join-Path $RelDir $f))) { throw "Missing release image: $f" }
}

$dev = (& $fb devices | Select-Object -First 1)
if (-not $dev) { throw "No fastboot device detected. Connect USB 2.0 (black) port after 'adb reboot bootloader'." }
$Serial = ($dev -split "\s+")[0]
if ($Serial -match '\?') {
    throw "USB serial unreadable ($Serial) - unplug USB from LAPTOP for 2 seconds, replug (keep STB USB 2.0 connected), and retry."
}
Write-Host "Using fastboot device: $Serial" -ForegroundColor Cyan

Write-Host "[1/5] Flashing vbmeta..." -ForegroundColor Cyan
& $fb -s $Serial --disable-verity --disable-verification flash vbmeta (Join-Path $RelDir "vbmeta.img"); if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[2/5] Flashing logo..." -ForegroundColor Cyan
& $fb -s $Serial flash logo (Join-Path $RelDir "logo_custom.img"); if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[3/5] Flashing odm_ext..." -ForegroundColor Cyan
& $fb -s $Serial flash odm_ext (Join-Path $RelDir "odm_ext_custom.img"); if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[4/5] Flashing boot (Magisk 31.1)..." -ForegroundColor Cyan
& $fb -s $Serial flash boot (Join-Path $RelDir "boot.img"); if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[5/5] Flashing super_custom.img (~1.84 GB in 64MB chunks, please wait)..." -ForegroundColor Yellow
& $fb -s $Serial -S 64M flash super (Join-Path $RelDir "super_custom.img"); if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if ($WipeUserdata) {
    Write-Host "[Optional] Wiping userdata & cache..." -ForegroundColor Yellow
    & $fb -s $Serial -w
}

Write-Host "JHSD200 Custom OS flashed successfully! Rebooting..." -ForegroundColor Green
& $fb -s $Serial reboot
