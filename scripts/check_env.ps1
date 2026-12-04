# فحص الجهاز قبل بدء المشروع (قراءة فقط: لا يثبّت شيئاً ولا يفتح أي برنامج)
# Device check before the project starts (READ ONLY: installs nothing, launches no program window).
#
#   powershell -ExecutionPolicy Bypass -File <skill>\scripts\check_env.ps1 [-Project <dir>] [-Json]
#
# -Project  the project folder (its drive is checked for free space; its tools\ folder is searched too)
# -Json     print only a JSON summary (for other scripts)
# Verdict: يكفي (enough) / يكفي مع ملاحظات (enough, with notes) / لا يكفي (not enough), with reasons.
param(
    [string]$Project = ".",
    [switch]$Json
)
$ErrorActionPreference = 'SilentlyContinue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }

$MIN_RAM_GB = 8; $REC_RAM_GB = 16; $MIN_DISK_GB = 10; $MIN_W = 1366; $MIN_H = 768
$PY_PACKAGES = [ordered]@{ 'python-docx' = 'docx'; 'Pillow' = 'PIL'; 'lxml' = 'lxml'; 'segno' = 'segno'; 'fonttools' = 'fontTools'; 'pywin32' = 'win32com' }

$projectFull = (Resolve-Path -LiteralPath $Project -ErrorAction SilentlyContinue).Path
if (-not $projectFull) { $projectFull = [System.IO.Path]::GetFullPath($Project) }

$blocking = New-Object System.Collections.ArrayList   # reasons for «لا يكفي»
$notes = New-Object System.Collections.ArrayList      # reasons for «يكفي مع ملاحظات»
$report = [ordered]@{}

function Add-Block([string]$ar, [string]$en) { [void]$blocking.Add([ordered]@{ ar = $ar; en = $en }) }
function Add-Note([string]$ar, [string]$en) { [void]$notes.Add([ordered]@{ ar = $ar; en = $en }) }

function First-Existing([string[]]$paths) {
    foreach ($p in $paths) { if ($p -and (Test-Path -LiteralPath $p)) { return (Resolve-Path -LiteralPath $p).Path } }
    return $null
}
function From-AppPaths([string]$exe) {
    foreach ($root in 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths', 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths') {
        $k = Get-ItemProperty -LiteralPath (Join-Path $root $exe) -ErrorAction SilentlyContinue
        if ($k -and $k.'(default)') {
            $p = $k.'(default)'.Trim('"')
            if (Test-Path -LiteralPath $p) { return $p }
        }
    }
    return $null
}
function From-Uninstall([string]$namePattern, [string]$exe) {
    foreach ($root in 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall', 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall') {
        foreach ($k in (Get-ChildItem -LiteralPath $root -ErrorAction SilentlyContinue)) {
            $p = Get-ItemProperty -LiteralPath $k.PSPath -ErrorAction SilentlyContinue
            if ($p.DisplayName -and $p.DisplayName -like $namePattern) {
                foreach ($cand in @($p.InstallLocation, $(if ($p.DisplayIcon) { ($p.DisplayIcon -split ',')[0].Trim('"') }))) {
                    if (-not $cand) { continue }
                    if ((Test-Path -LiteralPath $cand -PathType Leaf) -and $cand -like "*$exe") { return $cand }
                    $j = Join-Path $cand $exe
                    if (Test-Path -LiteralPath $j) { return $j }
                }
            }
        }
    }
    return $null
}
function From-Path([string]$cmd) {
    $c = Get-Command $cmd -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($c) { return $c.Source }
    return $null
}
function Tool([string]$name, $path, [string]$version = "") {
    $o = [ordered]@{ name = $name; found = [bool]$path; path = $(if ($path) { $path } else { "" }) }
    if ($version) { $o.version = $version }
    return $o
}

# ---------------------------------------------------------------- Windows
$os = Get-CimInstance Win32_OperatingSystem
$build = 0; [void][int]::TryParse(($os.BuildNumber), [ref]$build)
$is64 = [Environment]::Is64BitOperatingSystem
$winName = if ($build -ge 22000) { 'Windows 11' } elseif ($build -ge 10240) { 'Windows 10' } else { 'older Windows' }
$report.os = [ordered]@{ caption = "$($os.Caption)"; version = "$($os.Version)"; build = $build; name = $winName; is64bit = $is64 }
if ($build -lt 10240) { Add-Block "نظام التشغيل أقدم من Windows 10" "Windows is older than Windows 10" }
if (-not $is64) { Add-Block "نظام التشغيل ليس 64-بت" "Windows is not 64-bit" }

# ---------------------------------------------------------------- CPU / RAM
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$cores = (Get-CimInstance Win32_Processor | Measure-Object -Property NumberOfCores -Sum).Sum
$threads = (Get-CimInstance Win32_Processor | Measure-Object -Property NumberOfLogicalProcessors -Sum).Sum
$report.cpu = [ordered]@{ name = "$($cpu.Name)".Trim(); cores = [int]$cores; threads = [int]$threads }
if ($cores -and $cores -lt 2) { Add-Note "المعالج بنواة واحدة: التحويل والتصوير سيكونان بطيئين" "single-core CPU: conversions will be slow" }

$ramGB = [Math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
$report.ram_gb = $ramGB
if ($ramGB -lt ($MIN_RAM_GB - 0.6)) { Add-Block "الذاكرة $ramGB GB أقل من الحد الأدنى $MIN_RAM_GB GB" "RAM $ramGB GB is below the minimum $MIN_RAM_GB GB" }
elseif ($ramGB -lt ($REC_RAM_GB - 0.6)) { Add-Note "الذاكرة $ramGB GB تكفي، والموصى به $REC_RAM_GB GB: أغلق البرامج غير المستعملة أثناء العمل" "RAM $ramGB GB is enough; $REC_RAM_GB GB recommended" }

# ---------------------------------------------------------------- disk
$drive = [System.IO.Path]::GetPathRoot($projectFull)
$disk = Get-CimInstance Win32_LogicalDisk -Filter ("DeviceID='" + $drive.TrimEnd('\') + "'")
$freeGB = if ($disk) { [Math]::Round($disk.FreeSpace / 1GB, 1) } else { -1 }
$report.disk = [ordered]@{ project = $projectFull; drive = $drive; free_gb = $freeGB }
if ($freeGB -ge 0 -and $freeGB -lt $MIN_DISK_GB) { Add-Block "المساحة الفارغة في القرص $drive هي $freeGB GB، والمطلوب $MIN_DISK_GB GB على الأقل" "free space on $drive is $freeGB GB, need $MIN_DISK_GB GB" }

# ---------------------------------------------------------------- screen (real pixels, not scaled)
$screens = @()
try {
    Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public static class DpiTool { [DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); }' -ErrorAction Stop
    [void][DpiTool]::SetProcessDPIAware()
} catch { }
try {
    Add-Type -AssemblyName System.Windows.Forms -ErrorAction Stop
    foreach ($s in [System.Windows.Forms.Screen]::AllScreens) { $screens += [ordered]@{ width = $s.Bounds.Width; height = $s.Bounds.Height; primary = $s.Primary } }
} catch { }
if (-not $screens) {
    foreach ($v in (Get-CimInstance Win32_VideoController)) {
        if ($v.CurrentHorizontalResolution) { $screens += [ordered]@{ width = [int]$v.CurrentHorizontalResolution; height = [int]$v.CurrentVerticalResolution; primary = $false } }
    }
}
$best = $screens | Sort-Object { $_.width * $_.height } -Descending | Select-Object -First 1
$report.screens = $screens
if (-not $best) { Add-Note "تعذّر قراءة دقة الشاشة" "could not read the screen resolution" }
elseif ($best.width -lt $MIN_W -or $best.height -lt $MIN_H) { Add-Block "دقة الشاشة $($best.width)x$($best.height) أقل من $($MIN_W)x$($MIN_H)" "screen $($best.width)x$($best.height) is below $($MIN_W)x$($MIN_H)" }

# ---------------------------------------------------------------- Microsoft Word (registry only, Word is not started)
$wordProgId = Test-Path -LiteralPath 'Registry::HKEY_CLASSES_ROOT\Word.Application\CLSID'
$wordExe = From-AppPaths 'Winword.exe'
if (-not $wordExe) { $wordExe = First-Existing @("$env:ProgramFiles\Microsoft Office\root\Office16\WINWORD.EXE", "${env:ProgramFiles(x86)}\Microsoft Office\root\Office16\WINWORD.EXE", "$env:ProgramFiles\Microsoft Office\Office16\WINWORD.EXE") }
$wordVer = ""
if ($wordExe) { $wordVer = (Get-Item -LiteralPath $wordExe).VersionInfo.ProductVersion }
$report.word = [ordered]@{ name = 'Microsoft Word'; found = ($wordProgId -or [bool]$wordExe); com_progid = $wordProgId; path = "$wordExe"; version = "$wordVer" }
if (-not $report.word.found) { Add-Block "برنامج Microsoft Word غير مثبّت: الكتاب وخطة الدرس والتوثيق تمر به (ثبّته من حساب الجامعة في Office 365)" "Microsoft Word is not installed (needed for the book, the plan and the documentation)" }
elseif (-not $wordProgId) { Add-Note "Word موجود لكن تسجيله للأتمتة (Word.Application) غير موجود: تحويل PDF الآلي قد لا يعمل؛ أصلح Office من الإعدادات" "Word found but Word.Application is not registered: automatic PDF may fail" }

# ---------------------------------------------------------------- calibre, Sigil
$calibre = From-AppPaths 'calibre.exe'
if (-not $calibre) { $calibre = First-Existing @("$env:ProgramFiles\Calibre2\calibre.exe", "${env:ProgramFiles(x86)}\Calibre2\calibre.exe", "$env:LOCALAPPDATA\Programs\Calibre2\calibre.exe") }
if (-not $calibre) { $calibre = From-Uninstall 'calibre*' 'calibre.exe' }
if (-not $calibre) { $calibre = From-Path 'calibre' }
$calVer = if ($calibre) { (Get-Item -LiteralPath $calibre).VersionInfo.ProductVersion } else { "" }
$report.calibre = Tool 'calibre' $calibre "$calVer"
if (-not $calibre) { Add-Note "calibre غير مثبّت: نزّله مجاناً من calibre-ebook.com" "calibre is missing (free: calibre-ebook.com)" }

$sigil = From-AppPaths 'Sigil.exe'
if (-not $sigil) { $sigil = First-Existing @("$env:ProgramFiles\Sigil\Sigil.exe", "${env:ProgramFiles(x86)}\Sigil\Sigil.exe", "$env:LOCALAPPDATA\Programs\Sigil\Sigil.exe") }
if (-not $sigil) { $sigil = From-Uninstall 'Sigil*' 'Sigil.exe' }
$sigVer = if ($sigil) { (Get-Item -LiteralPath $sigil).VersionInfo.ProductVersion } else { "" }
$report.sigil = Tool 'Sigil' $sigil "$sigVer"
if (-not $sigil) { Add-Note "Sigil غير مثبّت: نزّله مجاناً من sigil-ebook.com" "Sigil is missing (free: sigil-ebook.com)" }

# ---------------------------------------------------------------- Python and its packages
$pyExe = $null
foreach ($c in (Get-Command python, python3 -CommandType Application -ErrorAction SilentlyContinue)) {
    if ($c.Source -notlike '*\WindowsApps\*') { $pyExe = $c.Source; break }   # the WindowsApps one only opens the Store
}
if (-not $pyExe) {
    $py = From-Path 'py'
    if ($py) {
        $out = & $py -3 -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $out) { $pyExe = "$out".Trim() }
    }
}
$pyInfo = [ordered]@{ name = 'Python'; found = [bool]$pyExe; path = "$pyExe"; version = ""; ok_version = $false; packages = [ordered]@{} }
if ($pyExe) {
    $mods = ($PY_PACKAGES.Values | ForEach-Object { "'$_'" }) -join ','
    $code = "import sys,importlib.util as u; print('%d.%d.%d' % sys.version_info[:3]); print(' '.join('1' if u.find_spec(m) else '0' for m in [$mods]))"
    # not -I: that would hide packages installed with --user. Run from TEMP so no local file shadows a module.
    Push-Location $env:TEMP
    $lines = & $pyExe -E -c $code 2>$null
    Pop-Location
    if ($lines) {
        $pyInfo.version = "$($lines[0])".Trim()
        $parts = $pyInfo.version.Split('.')
        $pyInfo.ok_version = ([int]$parts[0] -gt 3) -or ([int]$parts[0] -eq 3 -and [int]$parts[1] -ge 10)
        $flags = "$($lines[1])".Trim().Split(' ')
        $i = 0
        foreach ($k in $PY_PACKAGES.Keys) { $pyInfo.packages[$k] = ($flags[$i] -eq '1'); $i++ }
    }
}
$report.python = $pyInfo
if (-not $pyExe) { Add-Note "Python غير مثبّت: ثبّت Python 3.12 من python.org (فعّل Add python.exe to PATH)" "Python is missing (python.org, tick Add to PATH)" }
elseif (-not $pyInfo.ok_version) { Add-Note "إصدار Python هو $($pyInfo.version) والمطلوب 3.10 أو أحدث" "Python $($pyInfo.version) is older than 3.10" }
else {
    $missing = @($pyInfo.packages.Keys | Where-Object { -not $pyInfo.packages[$_] })
    if ($missing.Count) { Add-Note ("حزم Python ناقصة: " + ($missing -join ', ') + " (ثبّتها: setup_tools.ps1 -Pip)") ("missing Python packages: " + ($missing -join ', ')) }
}

# ---------------------------------------------------------------- Git, browser, ffmpeg
$git = From-Path 'git'
if (-not $git) { $git = First-Existing @("$env:ProgramFiles\Git\cmd\git.exe", "$env:LOCALAPPDATA\Programs\Git\cmd\git.exe") }
$gitVer = ""
if ($git) { $gitVer = ("$(& $git --version 2>$null)" -replace 'git version ', '').Trim() }
$report.git = Tool 'Git' $git $gitVer
if (-not $git) { Add-Note "Git غير مثبّت (لنشر الموقع على GitHub Pages): git-scm.com" "Git is missing (git-scm.com)" }

$chrome = From-AppPaths 'chrome.exe'
if (-not $chrome) { $chrome = First-Existing @("$env:ProgramFiles\Google\Chrome\Application\chrome.exe", "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe", "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe") }
$edge = From-AppPaths 'msedge.exe'
if (-not $edge) { $edge = First-Existing @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe") }
$report.chrome = Tool 'Google Chrome' $chrome
$report.edge = Tool 'Microsoft Edge' $edge
if (-not $chrome -and -not $edge) { Add-Note "لا يوجد Chrome ولا Edge: ثبّت أحدهما لمعاينة المواقع" "neither Chrome nor Edge found" }

$ffmpeg = From-Path 'ffmpeg'
if (-not $ffmpeg) {
    $local = Join-Path $projectFull 'tools\ffmpeg'
    if (Test-Path -LiteralPath $local) { $ffmpeg = (Get-ChildItem -LiteralPath $local -Recurse -Filter ffmpeg.exe -ErrorAction SilentlyContinue | Select-Object -First 1).FullName }
}
$report.ffmpeg = Tool 'ffmpeg' $ffmpeg
if (-not $ffmpeg) { Add-Note "ffmpeg غير موجود (لتقطيع تسجيل الصوت): setup_tools.ps1 -Ffmpeg" "ffmpeg is missing (setup_tools.ps1 -Ffmpeg)" }

# project tools fetched by setup_tools.ps1 (information only)
$report.project_tools = [ordered]@{
    epubcheck = [bool](Get-ChildItem -LiteralPath (Join-Path $projectFull 'tools\epubcheck') -Recurse -Filter 'epubcheck.jar' -ErrorAction SilentlyContinue | Select-Object -First 1)
    jre       = [bool](Get-ChildItem -LiteralPath (Join-Path $projectFull 'tools\jre') -Recurse -Filter 'java.exe' -ErrorAction SilentlyContinue | Select-Object -First 1)
    font      = [bool](Get-ChildItem -LiteralPath (Join-Path $projectFull 'tools\fonts') -Filter '*.ttf' -ErrorAction SilentlyContinue | Select-Object -First 1)
}

# ---------------------------------------------------------------- verdict
if ($blocking.Count) { $verdict = 'لا يكفي'; $verdictEn = 'not enough' }
elseif ($notes.Count) { $verdict = 'يكفي مع ملاحظات'; $verdictEn = 'enough, with notes' }
else { $verdict = 'يكفي'; $verdictEn = 'enough' }
$report.verdict = $verdict
$report.verdict_en = $verdictEn
$report.blocking = $blocking
$report.notes = $notes

if ($Json) {
    $report | ConvertTo-Json -Depth 6
    exit 0
}

function Line([string]$label, [string]$value, [bool]$ok = $true) {
    $mark = if ($ok) { '[OK]  ' } else { '[--]  ' }
    "{0}{1,-26} {2}" -f $mark, $label, $value
}
function ToolLine($t) {
    if ($t.found) { Line $t.name ("موجود / found  " + $t.path + $(if ($t.version) { "  (" + $t.version + ")" } else { "" })) $true }
    else { Line $t.name "غير موجود / missing" $false }
}

""
"==== فحص الجهاز لمشروع TCIT419 / Device check ===="
Line 'Windows' ("$($report.os.caption) (build $build, " + $(if ($is64) { '64-bit' } else { '32-bit' }) + ")") ($build -ge 10240 -and $is64)
Line 'CPU / المعالج' ("$($report.cpu.name), $cores cores / $threads threads") $true
Line 'RAM / الذاكرة' ("$ramGB GB (الحد الأدنى $MIN_RAM_GB، الموصى به $REC_RAM_GB)") ($ramGB -ge ($MIN_RAM_GB - 0.6))
Line 'Disk / القرص' ("$freeGB GB فارغة في $drive (المطلوب $MIN_DISK_GB)") ($freeGB -ge $MIN_DISK_GB)
if ($best) { Line 'Screen / الشاشة' ("$($best.width)x$($best.height) (الحد الأدنى $($MIN_W)x$($MIN_H))") ($best.width -ge $MIN_W -and $best.height -ge $MIN_H) }
if ($report.word.found) { Line 'Microsoft Word' ("موجود / found  $wordExe" + $(if ($wordVer) { "  ($wordVer)" } else { "" }) + $(if ($wordProgId) { "  [Word.Application]" } else { "" })) $true }
else { Line 'Microsoft Word' "غير موجود / missing" $false }
ToolLine $report.calibre
ToolLine $report.sigil
if ($pyExe) {
    Line 'Python' ("$($pyInfo.version)  $pyExe") $pyInfo.ok_version
    foreach ($k in $pyInfo.packages.Keys) { Line ("  - " + $k) $(if ($pyInfo.packages[$k]) { 'موجودة / installed' } else { 'ناقصة / missing' }) $pyInfo.packages[$k] }
} else { Line 'Python' "غير موجود / missing" $false }
ToolLine $report.git
ToolLine $report.chrome
ToolLine $report.edge
ToolLine $report.ffmpeg
""
"الحكم / Verdict: $verdict ($verdictEn)"
if ($blocking.Count) { "أسباب عدم الكفاية / blocking:"; $i = 1; foreach ($b in $blocking) { "  $i. $($b.ar)  |  $($b.en)"; $i++ } }
if ($notes.Count) { "ملاحظات / notes:"; $i = 1; foreach ($n in $notes) { "  $i. $($n.ar)  |  $($n.en)"; $i++ } }
""
