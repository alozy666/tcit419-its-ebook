# Run the official W3C EPUBCheck on an EPUB. It only reads the book.
#
#   powershell -File <skill>\scripts\epubcheck.ps1 -Epub book\out\book.epub [-Project <dir>] [-Json docs\epubcheck.json]
#   powershell -File <skill>\scripts\epubcheck.ps1 -Epub <file> -Java <java.exe> -Jar <epubcheck.jar>
#
# Where Java and EPUBCheck are looked for (first found wins):
#   -Java / -Jar parameters  >  <Project>\tools\jre\*\bin\java.exe and <Project>\tools\epubcheck\**\epubcheck.jar
#   >  JAVA_HOME  >  java on the PATH.          <Project> defaults to the current folder.
# Exit code: the EPUBCheck exit code (0 = no errors), so a caller can test it.
#
# Why drive letters: Java on Windows often cannot start from, or read, a path that contains Arabic letters
# (an Arabic folder name or user name). Every such folder (the book's, Java's, EPUBCheck's) is mapped to a free
# drive letter with `subst` for the duration of the check, then the letter is removed again.
param(
    [Parameter(Mandatory = $true)][string]$Epub,
    [string]$Project = "",
    [string]$Java = "",
    [string]$Jar = "",
    [string]$Json = ""
)
$ErrorActionPreference = 'Stop'
if (-not $Project) { $Project = (Get-Location).Path }
$Project = [System.IO.Path]::GetFullPath($Project)

function Resolve-Full([string]$path) {
    if ([System.IO.Path]::IsPathRooted($path)) { return [System.IO.Path]::GetFullPath($path) }
    return [System.IO.Path]::GetFullPath((Join-Path $Project $path))
}

$epubFull = Resolve-Full $Epub
if (-not (Test-Path -LiteralPath $epubFull)) { throw "EPUB not found: $epubFull" }

if ($Java) { $javaFull = Resolve-Full $Java }
else {
    $found = Get-ChildItem -Path (Join-Path $Project 'tools\jre') -Filter 'java.exe' -Recurse -ErrorAction SilentlyContinue |
        Where-Object { $_.Directory.Name -eq 'bin' } | Select-Object -First 1
    if ($found) { $javaFull = $found.FullName }
    elseif ($env:JAVA_HOME -and (Test-Path (Join-Path $env:JAVA_HOME 'bin\java.exe'))) { $javaFull = Join-Path $env:JAVA_HOME 'bin\java.exe' }
    else {
        $cmd = Get-Command java.exe -ErrorAction SilentlyContinue
        if ($cmd) { $javaFull = $cmd.Source } else { throw "Java not found. Put a Java runtime in $Project\tools\jre\ (setup_tools.ps1) or pass -Java <java.exe>." }
    }
}
if ($Jar) { $jarFull = Resolve-Full $Jar }
else {
    $found = Get-ChildItem -Path (Join-Path $Project 'tools\epubcheck') -Filter 'epubcheck.jar' -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($found) { $jarFull = $found.FullName } else { throw "epubcheck.jar not found under $Project\tools\epubcheck\ (setup_tools.ps1), or pass -Jar <epubcheck.jar>." }
}
if (-not (Test-Path -LiteralPath $javaFull)) { throw "java.exe not found: $javaFull" }
if (-not (Test-Path -LiteralPath $jarFull)) { throw "epubcheck.jar not found: $jarFull" }

$mapped = @()
function Test-Ascii([string]$s) { return -not ($s.ToCharArray() | Where-Object { [int]$_ -gt 127 }) }
function Get-AsciiDir([string]$dir) {
    # a folder whose path is plain ASCII is used as it is; any other gets its own drive letter
    if (Test-Ascii $dir) { return $dir.TrimEnd('\') }
    foreach ($m in $script:mapped) { if ($m.Dir -eq $dir) { return "$($m.Letter):" } }
    $used = (Get-PSDrive -PSProvider FileSystem).Name + ($script:mapped | ForEach-Object { $_.Letter })
    $letter = @('X', 'Y', 'W', 'V', 'T', 'S', 'R', 'Q', 'P', 'O', 'N') | Where-Object { $used -notcontains $_ } | Select-Object -First 1
    if (-not $letter) { throw "No free drive letter for $dir" }
    cmd /c "subst ${letter}: `"$dir`"" | Out-Null
    $script:mapped += [pscustomobject]@{ Letter = $letter; Dir = $dir }
    return "${letter}:"
}

$code = 1
try {
    # Java: map the runtime's own folder (the parent of bin) so that it finds its lib folder beside bin
    $javaHome = Split-Path -Parent (Split-Path -Parent $javaFull)
    $javaExe = (Get-AsciiDir $javaHome) + '\bin\' + (Split-Path -Leaf $javaFull)
    $jarPath = (Get-AsciiDir (Split-Path -Parent $jarFull)) + '\' + (Split-Path -Leaf $jarFull)
    $epubPath = (Get-AsciiDir (Split-Path -Parent $epubFull)) + '\' + (Split-Path -Leaf $epubFull)
    if (-not (Test-Ascii (Split-Path -Leaf $epubFull))) { throw "Give the EPUB an English file name (lowercase, no spaces): $(Split-Path -Leaf $epubFull)" }
    # English locale: with an Arabic system locale Java prints the message counts in Arabic-Indic digits,
    # which the console shows as "?".
    $jargs = @('-Duser.language=en', '-Duser.country=US', '-jar', $jarPath, $epubPath)
    if ($Json) {
        $jsonFull = Resolve-Full $Json
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $jsonFull) | Out-Null
        $jargs += @('--json', ((Get-AsciiDir (Split-Path -Parent $jsonFull)) + '\' + (Split-Path -Leaf $jsonFull)))
    }
    $ErrorActionPreference = 'Continue'          # Java writes its report to stderr; that is not a script error
    & $javaExe @jargs 2>&1 | ForEach-Object { "$_" } | Where-Object { $_ -and $_ -notmatch 'RemoteException' }
    $code = $LASTEXITCODE
    "EPUBCheck exit code: $code (0 = no errors)"
}
finally {
    foreach ($m in $mapped) { cmd /c "subst $($m.Letter): /D" | Out-Null }
}
exit $code
