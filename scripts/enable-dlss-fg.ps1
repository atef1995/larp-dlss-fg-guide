# Enables DLSS frame generation on RTX 20/30 cards through Streamline + the MFG unlocker.
#
#   .\enable-dlss-fg.ps1 -LarpRoot "C:\path\to\Larp"
#
# Downloads NVIDIA's Streamline SDK release, takes the seven runtime DLLs out of bin/x64,
# puts them in <LarpRoot>\bin\streamline, copies the unlocker's winmm.dll into
# <LarpRoot>\bin\mfg, and adds two environment lines to <LarpRoot>\bin\launch.ps1.
#
# Options:
#   -StreamlineVersion v2.14.16   which release to fetch
#   -StreamlineZip <path>         use a zip you already have instead of downloading
#   -SkipDownload                 use a local streamline\ folder next to this script
#   -UnlockerDll <path>           the unlocker's winmm.dll, if it is not in mfg\ next to this script
#
# The unlocker DLL is third-party and is not downloaded; you have to supply it.

param(
    [string]$LarpRoot,
    [string]$StreamlineVersion = 'v2.14.16',
    [string]$StreamlineZip,
    [switch]$SkipDownload,
    [string]$UnlockerDll
)

$ErrorActionPreference = 'Stop'

if (-not $LarpRoot) { $LarpRoot = $env:LARPFG_ROOT }
if (-not $LarpRoot) {
    Write-Host 'No Larp folder given. Run enable-dlss-fg.cmd instead, or pass -LarpRoot.'
    exit 1
}

function Resolve-LarpRoot([string]$path) {
    # Accepts the package folder, the folder above it, or the bin folder itself, and returns
    # whichever folder actually holds bin\larp.exe. Returns $null when it cannot tell.
    $clean = $path.Trim().Trim('"').TrimEnd('\', '/')
    if (-not $clean) { return $null }
    $full = [IO.Path]::GetFullPath($clean).TrimEnd('\')
    $candidates = @()
    foreach ($p in @($full, (Split-Path -Parent $full))) {
        if ($p -and (Test-Path -LiteralPath (Join-Path $p 'bin\larp.exe'))) { $candidates += $p }
    }
    if ($candidates.Count -eq 0 -and (Test-Path -LiteralPath $full)) {
        $children = Get-ChildItem -LiteralPath $full -Directory -ErrorAction SilentlyContinue |
            Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'bin\larp.exe') }
        $candidates += @($children | ForEach-Object { $_.FullName })
    }
    if ($candidates.Count -eq 1) { return $candidates[0] }
    return $null
}

$asked = $LarpRoot
$resolved = Resolve-LarpRoot $LarpRoot
if (-not $resolved) {
    Write-Host ""
    Write-Host "no bin\larp.exe found from '$asked'. Give the folder that holds bin (for example ...\CNF-Larp-Community), not the bin folder itself."
    Write-Host ""
    exit 1
}
if ($resolved -ne [IO.Path]::GetFullPath($asked).TrimEnd('\')) {
    Write-Host "found the package at $resolved"
}
$LarpRoot = $resolved

$bin = Join-Path $LarpRoot 'bin'
$launcher = Join-Path $bin 'launch.ps1'

$wanted = @(
    'sl.interposer.dll', 'sl.common.dll', 'sl.dlss_g.dll',
    'sl.dlss.dll', 'sl.pcl.dll', 'sl.reflex.dll', 'nvngx_dlssg.dll'
)

$destStreamline = Join-Path $bin 'streamline'
$destMfg = Join-Path $bin 'mfg'
New-Item -ItemType Directory -Force -Path $destStreamline, $destMfg | Out-Null

# --- Streamline runtime -------------------------------------------------------
$localFolder = Join-Path $PSScriptRoot 'streamline'
$haveRuntime = $false

if ($SkipDownload -or (Test-Path -LiteralPath (Join-Path $localFolder 'sl.interposer.dll'))) {
    if (-not (Test-Path -LiteralPath (Join-Path $localFolder 'sl.interposer.dll'))) {
        throw "-SkipDownload given, but $localFolder has no sl.interposer.dll"
    }
    foreach ($name in $wanted) {
        $src = Join-Path $localFolder $name
        if (-not (Test-Path -LiteralPath $src)) { throw "local folder is incomplete: $name is missing" }
        Copy-Item -LiteralPath $src -Destination $destStreamline -Force
    }
    Write-Host "Streamline copied from $localFolder"
    $haveRuntime = $true
}

if (-not $haveRuntime) {
    $zip = $StreamlineZip
    if (-not $zip) {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        $zip = Join-Path $env:TEMP "streamline-sdk-$StreamlineVersion.zip"
        $url = "https://github.com/NVIDIA-RTX/Streamline/releases/download/$StreamlineVersion/streamline-sdk-$StreamlineVersion.zip"
        Write-Host "downloading $url"
        if (Get-Command curl.exe -ErrorAction SilentlyContinue) {
            & curl.exe -L --fail --silent --show-error -o $zip $url
            if ($LASTEXITCODE -ne 0) { throw "curl failed with exit code $LASTEXITCODE" }
        } else {
            Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing
        }
    }
    if (-not (Test-Path -LiteralPath $zip)) { throw "zip not found: $zip" }
    Write-Host ("archive {0:N1} MB" -f ((Get-Item -LiteralPath $zip).Length / 1MB))

    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $archive = [IO.Compression.ZipFile]::OpenRead($zip)
    try {
        foreach ($name in $wanted) {
            $entry = $archive.Entries | Where-Object { $_.FullName -eq "bin/x64/$name" } | Select-Object -First 1
            if (-not $entry) {
                throw "the archive has no bin/x64/$name (wrong version? try another -StreamlineVersion)"
            }
            $out = Join-Path $destStreamline $name
            [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $out, $true)
            Write-Host ("  {0,-20} {1,10:N0} bytes" -f $name, (Get-Item -LiteralPath $out).Length)
        }
    } finally {
        $archive.Dispose()
    }
    if (-not $StreamlineZip) { Remove-Item -LiteralPath $zip -Force }
}

# --- unlocker -----------------------------------------------------------------
$unlockerSource = if ($UnlockerDll) { $UnlockerDll } else { Join-Path $PSScriptRoot 'mfg\winmm.dll' }
if (Test-Path -LiteralPath $unlockerSource) {
    Copy-Item -LiteralPath $unlockerSource -Destination (Join-Path $destMfg 'winmm.dll') -Force
    Write-Host "unlocker copied from $unlockerSource"
} else {
    Write-Warning "no unlocker DLL at $unlockerSource; Streamline is installed, but DLSS frame"
    Write-Warning 'generation stays refused until winmm.dll is in bin\mfg or LARP_MFG_UNLOCKER_DLL names it.'
}

$modsCopy = Join-Path $LarpRoot 'mods\winmm.dll'
if (Test-Path -LiteralPath $modsCopy) {
    Write-Warning 'mods\winmm.dll also exists. Rename or remove it, or the unlocker is injected twice.'
}

# --- launcher -----------------------------------------------------------------
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$text = Get-Content -LiteralPath $launcher -Raw
$added = @()

foreach ($line in @("`$env:LARP_MFG_UNLOCKER = '1'", "`$env:LARP_FG_BACKEND   = 'streamline'")) {
    $key = ($line -split '=')[0].Trim()
    if ($text -match [regex]::Escape($key)) {
        Write-Host "already set: $key"
        continue
    }
    $added += $line
}

if ($added.Count -gt 0) {
    Copy-Item -LiteralPath $launcher -Destination "$launcher.bak-$stamp" -Force
    $anchor = "`$env:LARP_TRAINER = '1'"
    if ($text.Contains($anchor)) {
        $text = $text.Replace($anchor, ($anchor + "`r`n" + ($added -join "`r`n")))
    } else {
        $text = $text.TrimEnd() + "`r`n`r`n" + ($added -join "`r`n") + "`r`n"
    }
    [IO.File]::WriteAllText($launcher, $text, (New-Object System.Text.UTF8Encoding($false)))
    Write-Host "launcher updated (backup: launch.ps1.bak-$stamp)"
}

Write-Host ''
Write-Host 'Files in place. Two more things, both in the game:'
Write-Host '  1. Press F10, open Picture, set the upscaler to DLSS and the frame generation to 2x.'
Write-Host '  2. Confirm the NVIDIA shader heap with: bin\larp.exe nv-profile  (expect 1024 MiB on 8-10 GB).'
Write-Host ''
Write-Host 'After the first run, check logs\play.log for "DLSS Frame Generation switched on=true"'
Write-Host 'and compare "times between presents" against "ms/frame". Equal numbers mean no gain.'
