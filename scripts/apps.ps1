# Open calibre, the calibre e-book viewer or Sigil for the book project.
#
#   powershell -File <skill>\scripts\apps.ps1 -App calibre                                  (opens the program only)
#   powershell -File <skill>\scripts\apps.ps1 -App sigil  -File book\calibre\book.epub
#   powershell -File <skill>\scripts\apps.ps1 -App viewer -File book\out\book.epub
#   optional: -Project <dir> (default: the current folder)
#             -Profile <dir> (separate settings: <dir>\calibre and <dir>\sigil, so your own calibre/Sigil settings
#                             and library stay untouched; created on first use with English menus)
#             -Extra @('--open-at','search:word')   (more arguments for the program)
#
# The viewer ALWAYS opens a COPY of the book, in <Project>\book\out\_view\: when it closes, calibre's viewer writes the
# reading position INTO the EPUB it opened (META-INF/calibre_bookmarks.txt), and the book you hand in must stay
# exactly as Sigil saved it.
# For calibre this script only starts the program: adding the book and every step in calibre is done by you, by hand,
# with a screenshot of each step (templates\book\CALIBRE-STEPS.md).
param(
    [Parameter(Mandatory = $true)][ValidateSet('calibre', 'viewer', 'sigil')][string]$App,
    [string]$File = "",
    [string]$Project = "",
    [string]$Profile = "",
    [string[]]$Extra = @()
)
$ErrorActionPreference = 'Stop'
if (-not $Project) { $Project = (Get-Location).Path }
$Project = [System.IO.Path]::GetFullPath($Project)

$exeName = @{ calibre = 'calibre.exe'; viewer = 'ebook-viewer.exe'; sigil = 'Sigil.exe' }[$App]
$folders = @{ calibre = 'Calibre2'; viewer = 'Calibre2'; sigil = 'Sigil' }[$App]

function Find-Exe([string]$name, [string]$folder) {
    $candidates = @()
    foreach ($pf in @($env:ProgramFiles, ${env:ProgramFiles(x86)}, $env:ProgramW6432, (Join-Path $env:LOCALAPPDATA 'Programs'))) {
        if ($pf) { $candidates += (Join-Path (Join-Path $pf $folder) $name) }
    }
    # Windows records installed programs under "App Paths"; calibre registers calibre.exe there
    foreach ($hive in @('HKLM:', 'HKCU:', 'HKLM:\SOFTWARE\WOW6432Node')) {
        $base = if ($hive -like '*WOW6432Node') { $hive } else { "$hive\SOFTWARE" }
        foreach ($key in @($name, 'calibre.exe', 'Sigil.exe')) {
            $p = "$base\Microsoft\Windows\CurrentVersion\App Paths\$key"
            if (Test-Path $p) {
                $item = Get-ItemProperty -Path $p -ErrorAction SilentlyContinue
                $default = $item.'(default)'
                if ($default) {
                    $default = $default.Trim('"')
                    $candidates += (Join-Path (Split-Path -Parent $default) $name)
                }
                if ($item.Path) { $candidates += (Join-Path $item.Path.Trim('"') $name) }
            }
        }
    }
    $cmd = Get-Command $name -ErrorAction SilentlyContinue
    if ($cmd) { $candidates += $cmd.Source }
    foreach ($c in $candidates) { if ($c -and (Test-Path -LiteralPath $c)) { return $c } }
    return $null
}

$exe = Find-Exe $exeName $folders
if (-not $exe) {
    throw "$exeName was not found. Install it (calibre: https://calibre-ebook.com/download, Sigil: https://sigil-ebook.com) and run this again."
}

if ($App -eq 'calibre') {
    if ($File) { throw "For calibre this script only opens the program. Add the book yourself (Add books), as in CALIBRE-STEPS.md." }
    if (Get-Process calibre -ErrorAction SilentlyContinue) {
        throw "calibre is already open (look for its icon near the clock too). Quit it completely first."
    }
}

if ($Profile) {
    $prof = [System.IO.Path]::GetFullPath($Profile)
    $env:CALIBRE_CONFIG_DIRECTORY = Join-Path $prof 'calibre'
    $env:SIGIL_PREFS_DIR = Join-Path $prof 'sigil'
    # first use: English menus (the course steps name English menus), no welcome wizard, no update pop-up.
    # Existing files are never rewritten.
    $seed = @{
        'calibre\global.py.json'      = '{ "language": "en" }'
        'calibre\dynamic.pickle.json' = '{ "welcome_wizard_was_run": true }'
        'calibre\gui.json'            = '{ "quick_start_guide_added": true }'
        'calibre\gui.py.json'         = '{ "new_version_notification": false }'
        'sigil\sigil_v6.ini'          = "[user_preferences]`r`nui_language=en`r`n"
    }
    foreach ($rel in $seed.Keys) {
        $target = Join-Path $prof $rel
        if (-not (Test-Path -LiteralPath $target)) {
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
            [System.IO.File]::WriteAllText($target, $seed[$rel], (New-Object System.Text.UTF8Encoding($false)))
        }
    }
}

function Quote([string]$s) { '"' + $s + '"' }
$argList = @()
if ($App -eq 'calibre' -and $Profile) {
    $lib = Join-Path $Project 'book\calibre\library'
    New-Item -ItemType Directory -Force -Path $lib | Out-Null
    $argList += '--with-library'; $argList += (Quote $lib)
}
foreach ($x in $Extra) { $argList += $x }
if ($File) {
    $full = if ([System.IO.Path]::IsPathRooted($File)) { $File } else { Join-Path $Project $File }
    $full = [System.IO.Path]::GetFullPath($full)
    if (-not (Test-Path -LiteralPath $full)) { throw "File not found: $full" }
    if ($App -eq 'viewer') {
        $viewDir = Join-Path $Project 'book\out\_view'
        New-Item -ItemType Directory -Force -Path $viewDir | Out-Null
        $copy = Join-Path $viewDir (Split-Path -Leaf $full)
        if ($copy -ne $full) { Copy-Item -LiteralPath $full -Destination $copy -Force }
        $full = $copy
        "the viewer opens a copy: $copy"
    }
    $argList += (Quote $full)
}

if ($argList.Count -gt 0) { $p = Start-Process -FilePath $exe -ArgumentList $argList -PassThru }
else { $p = Start-Process -FilePath $exe -PassThru }
"started $App (pid $($p.Id))" + $(if ($Profile) { " with the settings in $Profile" } else { ' with your own settings' })
