# تنزيل أدوات المشروع إلى مجلد tools داخل المشروع (لا يثبّت شيئاً في النظام)
# Fetch the project's helper tools into <project>\tools\ (nothing is installed system-wide).
#
#   powershell -ExecutionPolicy Bypass -File <skill>\scripts\setup_tools.ps1 [-Project <dir>]            list only (default, no network)
#   ... setup_tools.ps1 -EpubCheck -Jre -Font             download these three (each item needs its own switch)
#   ... setup_tools.ps1 -Ffmpeg                           optional: portable ffmpeg (about 100 MB)
#   ... setup_tools.ps1 -Pip                              install the Python packages with "python -m pip install --user"
#   ... setup_tools.ps1 -EpubCheck -WhatIf                show what would happen, download nothing
#
# Items (all free; sources are the official publishers):
#   EpubCheck  W3C EPUBCheck 5.x zip, latest 5.x release on GitHub (w3c/epubcheck)  -> tools\epubcheck\
#   Jre        Eclipse Temurin JRE 21, Windows x64 zip, from the Adoptium API        -> tools\jre\
#   Font       IBM Plex Sans Arabic + Tajawal (Regular, Medium, Bold TTF) + their OFL licences,
#              from the official google/fonts GitHub repository                   -> tools\fonts\
#   Ffmpeg     ffmpeg "release essentials" build from gyan.dev                       -> tools\ffmpeg\
# Before each download it prints the file name, the URL and the size. SHA-256 is verified where the source publishes
# it (GitHub release digest, Adoptium checksum, gyan.dev .sha256 file); otherwise the computed SHA-256 is printed.
# Every archive is downloaded into its own empty folder (tools\_downloads\<item>\) and extracted from there.
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [string]$Project = ".",
    [switch]$EpubCheck,
    [switch]$Jre,
    [switch]$Font,
    [switch]$Ffmpeg,
    [switch]$Pip,
    [switch]$List,
    [switch]$Force
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

$projectFull = (Resolve-Path -LiteralPath $Project).Path
$tools = Join-Path $projectFull 'tools'
$dl = Join-Path $tools '_downloads'
$UA = @{ 'User-Agent' = 'tcit419-setup-tools'; 'Accept' = 'application/json' }
$PACKAGES = @('python-docx', 'Pillow', 'lxml', 'segno', 'fonttools', 'pywin32')

$CATALOG = [ordered]@{
    EpubCheck = [ordered]@{ what = 'W3C EPUBCheck 5.x (zip)'; source = 'https://api.github.com/repos/w3c/epubcheck/releases'; approx = '~ 5 MB'; dest = 'tools\epubcheck\'; sha = 'GitHub release digest (when published)' }
    Jre       = [ordered]@{ what = 'Eclipse Temurin JRE 21, Windows x64 (zip)'; source = 'https://api.adoptium.net/v3/assets/latest/21/hotspot?architecture=x64&image_type=jre&os=windows&vendor=eclipse'; approx = '~ 45 MB'; dest = 'tools\jre\'; sha = 'Adoptium checksum' }
    Font      = [ordered]@{ what = 'IBM Plex Sans Arabic + Tajawal (TTF, OFL)'; source = 'https://github.com/google/fonts/tree/main/ofl/ibmplexsansarabic + /ofl/tajawal'; approx = '~ 1.5 MB'; dest = 'tools\fonts\'; sha = 'not published (SHA-256 printed)' }
    Ffmpeg    = [ordered]@{ what = 'ffmpeg release essentials (zip), optional'; source = 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip'; approx = '~ 100 MB'; dest = 'tools\ffmpeg\'; sha = 'gyan.dev .sha256 file' }
}

function Show-Catalog {
    ""
    "أدوات المشروع / Project tools  ->  $tools"
    foreach ($k in $CATALOG.Keys) {
        $c = $CATALOG[$k]
        "  -{0,-10} {1}" -f $k, $c.what
        "              source: $($c.source)"
        "              size:   $($c.approx)   ->  $($c.dest)   (SHA-256: $($c.sha))"
    }
    "  -Pip        python -m pip install --user $($PACKAGES -join ' ')"
    ""
    "لا يُنزَّل شيء إلا بمفتاح صريح لكل أداة، مثل: setup_tools.ps1 -EpubCheck -Jre -Font"
    "Nothing is downloaded unless you name each item, e.g.: setup_tools.ps1 -EpubCheck -Jre -Font   (add -WhatIf to preview)"
}

function Get-Json([string]$url) { Invoke-RestMethod -Uri $url -Headers $UA -UseBasicParsing }

function Format-Size([long]$bytes) { if ($bytes -le 0) { return 'unknown size' } "{0:N1} MB" -f ($bytes / 1MB) }

function Save-File([string]$name, [string]$url, [long]$size, [string]$sha256, [string]$item) {
    $dir = Join-Path $dl $item
    $file = Join-Path $dir $name
    "  file: $name"
    "  url:  $url"
    "  size: $(Format-Size $size)"
    "  sha256 expected: $(if ($sha256) { $sha256 } else { 'not published by the source' })"
    if (-not $PSCmdlet.ShouldProcess($url, "download $name")) { return $null }
    if (Test-Path -LiteralPath $dir) { Remove-Item -LiteralPath $dir -Recurse -Force -Confirm:$false }
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    Invoke-WebRequest -Uri $url -OutFile $file -UseBasicParsing -Headers @{ 'User-Agent' = 'tcit419-setup-tools' }
    $got = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLower()
    if ($sha256) {
        if ($got -ne $sha256.ToLower()) { Remove-Item -LiteralPath $file -Force -Confirm:$false; throw "SHA-256 mismatch for $name (expected $sha256, got $got). File removed." }
        "  sha256 verified: $got"
    } else { "  sha256 (computed, for your records): $got" }
    return $file
}

function Expand-Into([string]$zip, [string]$dest) {
    if (-not $zip) { return }
    if ((Test-Path -LiteralPath $dest) -and -not $Force) { throw "$dest already exists. Delete it yourself or pass -Force to replace it." }
    if (-not $PSCmdlet.ShouldProcess($dest, "extract $(Split-Path -Leaf $zip)")) { return }
    $tmp = Join-Path (Split-Path -Parent $zip) '_x'
    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force -Confirm:$false }
    Expand-Archive -LiteralPath $zip -DestinationPath $tmp -Force
    $inner = Get-ChildItem -LiteralPath $tmp
    $from = if ($inner.Count -eq 1 -and $inner[0].PSIsContainer) { $inner[0].FullName } else { $tmp }   # flatten the single top folder
    if (Test-Path -LiteralPath $dest) { Remove-Item -LiteralPath $dest -Recurse -Force -Confirm:$false }
    Move-Item -LiteralPath $from -Destination $dest
    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force -Confirm:$false }
    "  extracted -> $dest"
}

function Install-EpubCheck {
    "== EPUBCheck 5.x"
    $rels = Get-Json 'https://api.github.com/repos/w3c/epubcheck/releases?per_page=30'
    $rel = $rels | Where-Object { -not $_.prerelease -and -not $_.draft -and $_.tag_name -match '^v?5\.' } | Select-Object -First 1
    if (-not $rel) { throw 'no EPUBCheck 5.x release found on GitHub' }
    $asset = $rel.assets | Where-Object { $_.name -match '^epubcheck-5[\d.]*\.zip$' } | Select-Object -First 1
    if (-not $asset) { throw "release $($rel.tag_name) has no epubcheck-5.x.zip asset" }
    $sha = if ($asset.digest -and $asset.digest -like 'sha256:*') { $asset.digest.Substring(7) } else { '' }
    $zip = Save-File $asset.name $asset.browser_download_url ([long]$asset.size) $sha 'epubcheck'
    Expand-Into $zip (Join-Path $tools 'epubcheck')
}

function Install-Jre {
    "== Temurin JRE 21"
    $list = Get-Json $CATALOG.Jre.source
    $pkg = ($list | Where-Object { $_.binary.package.name -like '*.zip' } | Select-Object -First 1).binary.package
    if (-not $pkg) { throw 'Adoptium returned no Windows x64 JRE 21 zip' }
    $zip = Save-File $pkg.name $pkg.link ([long]$pkg.size) $pkg.checksum 'jre'
    Expand-Into $zip (Join-Path $tools 'jre')
}

function Install-Font {
    "== IBM Plex Sans Arabic + Tajawal (SIL Open Font License)"
    $fontsDir = Join-Path $tools 'fonts'
    $base = 'https://raw.githubusercontent.com/google/fonts/main/ofl/'
    $items = @()
    foreach ($w in 'Regular', 'Medium', 'Bold') {
        $items += @{ name = "IBMPlexSansArabic-$w.ttf"; url = $base + "ibmplexsansarabic/IBMPlexSansArabic-$w.ttf"; out = "IBMPlexSansArabic-$w.ttf" }
        $items += @{ name = "Tajawal-$w.ttf"; url = $base + "tajawal/Tajawal-$w.ttf"; out = "Tajawal-$w.ttf" }
    }
    $items += @{ name = 'OFL.txt (IBM Plex Sans Arabic)'; url = $base + 'ibmplexsansarabic/OFL.txt'; out = 'IBMPlexSansArabic-OFL.txt' }
    $items += @{ name = 'OFL.txt (Tajawal)'; url = $base + 'tajawal/OFL.txt'; out = 'Tajawal-OFL.txt' }
    foreach ($it in $items) {
        $dest = Join-Path $fontsDir $it.out
        if ((Test-Path -LiteralPath $dest) -and -not $Force) { "  $($it.out) already in tools\fonts (pass -Force to replace)"; continue }
        $f = Save-File $it.out $it.url 0 '' 'font'
        if ($f -and $PSCmdlet.ShouldProcess($dest, 'copy')) {
            New-Item -ItemType Directory -Force -Path $fontsDir | Out-Null
            Copy-Item -LiteralPath $f -Destination $dest -Force
            "  -> $dest"
        }
    }
    "  These files are for the e-book (Sigil: add them to Fonts). To use them in Word too, right-click each .ttf -> Install."
}

function Install-Ffmpeg {
    "== ffmpeg (gyan.dev release essentials)"
    $url = $CATALOG.Ffmpeg.source
    $sha = ''
    if ($PSCmdlet.ShouldProcess("$url.sha256", 'read the published checksum')) {
        $sha = ("$(Invoke-WebRequest -Uri ($url + '.sha256') -UseBasicParsing -Headers @{ 'User-Agent' = 'tcit419-setup-tools' } | Select-Object -ExpandProperty Content)".Trim() -split '\s+')[0]
    }
    $size = 0
    try { $size = [long](Invoke-WebRequest -Uri $url -Method Head -UseBasicParsing).Headers['Content-Length'] } catch { }
    $zip = Save-File 'ffmpeg-release-essentials.zip' $url $size $sha 'ffmpeg'
    Expand-Into $zip (Join-Path $tools 'ffmpeg')
    $exe = Get-ChildItem -LiteralPath (Join-Path $tools 'ffmpeg') -Recurse -Filter ffmpeg.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($exe) { "  ffmpeg: $($exe.FullName)" }
}

function Install-Pip {
    "== Python packages"
    $py = (Get-Command python -CommandType Application -ErrorAction SilentlyContinue | Where-Object { $_.Source -notlike '*\WindowsApps\*' } | Select-Object -First 1).Source
    if (-not $py) { throw 'python not found on PATH (install Python 3.10+ from python.org and tick "Add python.exe to PATH")' }
    $cmd = "`"$py`" -m pip install --user $($PACKAGES -join ' ')"
    "  command: $cmd"
    if (-not $PSCmdlet.ShouldProcess('pip', "install --user $($PACKAGES -join ' ')")) { return }
    & $py -m pip install --user @PACKAGES
    if ($LASTEXITCODE -ne 0) { throw "pip failed (exit $LASTEXITCODE)" }
}

$chosen = @()
if ($EpubCheck) { $chosen += 'EpubCheck' }
if ($Jre) { $chosen += 'Jre' }
if ($Font) { $chosen += 'Font' }
if ($Ffmpeg) { $chosen += 'Ffmpeg' }
if ($Pip) { $chosen += 'Pip' }

if ($List -or -not $chosen) { Show-Catalog; exit 0 }

if ($WhatIfPreference) {
    "WhatIf: nothing is downloaded, extracted or installed. Planned items: $($chosen -join ', ')"
    foreach ($k in $chosen) {
        if ($k -eq 'Pip') { "  -Pip: python -m pip install --user $($PACKAGES -join ' ')"; continue }
        $c = $CATALOG[$k]
        "  -${k}: $($c.what)  |  $($c.source)  |  $($c.approx)  ->  $($c.dest)"
    }
    exit 0
}

New-Item -ItemType Directory -Force -Path $tools | Out-Null
$failed = @()
foreach ($k in $chosen) {
    try { & "Install-$k" } catch { $failed += $k; "  FAILED: $($_.Exception.Message)" }
}
""
if ($failed) { "Problems: $($failed -join ', ')"; exit 1 }
"OK: $($chosen -join ', ')"
