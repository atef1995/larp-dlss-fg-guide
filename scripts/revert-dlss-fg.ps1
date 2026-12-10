# Undoes enable-dlss-fg.ps1.
#
#   .\revert-dlss-fg.ps1 -LarpRoot "C:\path\to\Larp"
#
# Removes bin\streamline and bin\mfg\winmm.dll, and comments the two environment lines
# out of bin\launch.ps1 (backup kept). The game then falls back to the default ngx path.

param(
    [string]$LarpRoot
)

$ErrorActionPreference = 'Stop'

if (-not $LarpRoot) { $LarpRoot = $env:LARPFG_ROOT }
if (-not $LarpRoot) {
    Write-Host 'No Larp folder given. Run enable-dlss-fg.cmd instead, or pass -LarpRoot.'
    exit 1
}

function Resolve-LarpRoot([string]$path) {
    # Accepts the package folder, the folder above it, or the bin folder itself.
    $clean = $path.Trim().Trim('"').TrimEnd('\', '/')
    if (-not $clean) { return $null }
    $full = [IO.Path]::GetFullPath($clean).TrimEnd('\')
    $candidates = @()
    foreach ($p in @($full, (Split-Path -Parent $full))) {
        if ($p -and (Test-Path -LiteralPath (Join-Path $p 'bin\launch.ps1'))) { $candidates += $p }
    }
    if ($candidates.Count -eq 0 -and (Test-Path -LiteralPath $full)) {
        $children = Get-ChildItem -LiteralPath $full -Directory -ErrorAction SilentlyContinue |
            Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'bin\launch.ps1') }
        $candidates += @($children | ForEach-Object { $_.FullName })
    }
    if ($candidates.Count -eq 1) { return $candidates[0] }
    return $null
}

$asked = $LarpRoot
$resolved = Resolve-LarpRoot $LarpRoot
if (-not $resolved) {
    Write-Host ""
    Write-Host "no bin\launch.ps1 found from '$asked'. Give the folder that holds bin, not the bin folder itself."
    Write-Host ""
    exit 1
}
if ($resolved -ne [IO.Path]::GetFullPath($asked).TrimEnd('\')) {
    Write-Host "found the package at $resolved"
}
$LarpRoot = $resolved

$bin = Join-Path $LarpRoot 'bin'
$launcher = Join-Path $bin 'launch.ps1'
if (-not (Test-Path -LiteralPath $launcher)) {
    throw "no launch.ps1 under $bin"
}

$streamline = Join-Path $bin 'streamline'
if (Test-Path -LiteralPath $streamline) {
    Remove-Item -LiteralPath $streamline -Recurse -Force
    Write-Host 'removed bin\streamline'
}

$dll = Join-Path $bin 'mfg\winmm.dll'
if (Test-Path -LiteralPath $dll) {
    Remove-Item -LiteralPath $dll -Force
    Write-Host 'removed bin\mfg\winmm.dll'
}

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$text = Get-Content -LiteralPath $launcher -Raw
$changed = $false

foreach ($key in @('$env:LARP_MFG_UNLOCKER', '$env:LARP_FG_BACKEND')) {
    $pattern = '(?m)^\s*' + [regex]::Escape($key) + '.*$'
    if ($text -match $pattern) {
        $text = [regex]::Replace($text, $pattern, { param($m) '# ' + $m.Value })
        $changed = $true
    }
}

if ($changed) {
    Copy-Item -LiteralPath $launcher -Destination "$launcher.bak-$stamp" -Force
    [IO.File]::WriteAllText($launcher, $text, (New-Object System.Text.UTF8Encoding($false)))
    Write-Host "launcher lines commented out (backup: launch.ps1.bak-$stamp)"
} else {
    Write-Host 'launcher had nothing to change'
}

Write-Host ''
Write-Host 'Reverted. Frame generation is back on the default path; if you want the layer'
Write-Host "own generator instead, set frame_generator = mvfg in the title's settings.ini."
