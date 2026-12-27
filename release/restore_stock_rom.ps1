param(
    [string]$FastbootExe = ""
)

$ErrorActionPreference = "Continue"
$RelDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Split-Path -Parent $RelDir
$DumpDir = Join-Path $RepoRoot "backup_stock\dump"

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
foreach ($f in @("vbmeta.img", "logo.img", "odm_ext.img", "boot.img", "super_stock.img")) {
    if (-not (Test-Path (Join-Path $DumpDir $f))) { throw "Missing stock image: $f in $DumpDir" }
}

$dev = (& $fb devices | Select-Object -First 1)
if (-not $dev) { throw "No fastboot device detected." }
$Serial = ($dev -split "\s+")[0]
if ($Serial -match '\?') {
    throw "USB serial unreadable ($Serial) - unplug USB from LAPTOP for 2 seconds, replug, and retry."
}

& $fb -s $Serial flash vbmeta (Join-Path $DumpDir "vbmeta.img"); if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $fb -s $Serial flash logo (Join-Path $DumpDir "logo.img"); if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $fb -s $Serial flash odm_ext (Join-Path $DumpDir "odm_ext.img"); if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $fb -s $Serial flash boot (Join-Path $DumpDir "boot.img"); if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $fb -s $Serial -S 64M flash super (Join-Path $DumpDir "super_stock.img"); if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $fb -s $Serial reboot
