# Show a Word file at a chosen page and zoom, for evidence screenshots (no clicking: Word is driven through COM).
#
#   powershell -ExecutionPolicy Bypass -File <skill>\scripts\word_view.ps1 -Open plan\lesson-plan.docx   open it read-only in a visible window
#   ... word_view.ps1 -Page 5                     go to a page and fit the whole page in the window
#   ... word_view.ps1 -Page 5 -Zoom 120           the same page at a chosen zoom (its top part)
#   ... word_view.ps1 -Page 1 -Grid 4x2           many pages at once (columns x rows)
#   ... word_view.ps1 -Page 1 -Grid 3x2 -Nav      with the Navigation pane (the headings of the file)
#   ... word_view.ps1 -Heading 12 [-Zoom 77]      the 12th heading (levels 1 and 2, in order) at the top of the window
#   ... word_view.ps1 -Close                      close that document only
#
# While the document is open the ribbon is folded (more room for the page) and the red spelling lines are hidden;
# -Close puts the ribbon back as it was. Word may already be open with your own files: this script never closes
# another document, and ends Word only when nothing else is open in it. Then take the picture with
#   python -X utf8 <skill>/scripts/shot.py snap --proc WINWORD.EXE --title "<file name>" --main-only --raise ...
param(
    [string]$Open = "",
    [int]$Page = 0,
    [int]$Zoom = 0,
    [string]$Grid = "",
    [string]$Size = "1400x1000",
    [switch]$Nav,
    [int]$Heading = 0,
    [switch]$Close
)
$ErrorActionPreference = 'Stop'
$marker = Join-Path $env:TEMP 'tcit419-word-view.txt'     # remembers the document's full name and the ribbon state

function Get-Word {
    try { return [Runtime.InteropServices.Marshal]::GetActiveObject('Word.Application') } catch { return $null }
}

if ($Open) {
    $full = (Resolve-Path -LiteralPath $Open).Path
    $word = Get-Word
    $started = $false
    if (-not $word) { $word = New-Object -ComObject Word.Application; $started = $true }
    $word.Visible = $true
    $doc = $word.Documents.Open($full, $false, $true, $false)   # read-only, not added to the recent files
    $win = $doc.ActiveWindow
    $win.WindowState = 0                                   # wdWindowStateNormal
    $w, $h = $Size.Split('x') | ForEach-Object { [int]$_ }
    # Word measures windows in points; 0.75 point per pixel at 100% display scale
    $win.Left = 20; $win.Top = 20; $win.Width = [int]($w * 0.75); $win.Height = [int]($h * 0.75)
    $win.View.Type = 3                                     # wdPrintView
    $doc.ShowSpellingErrors = $false
    $doc.ShowGrammaticalErrors = $false
    $folded = $word.CommandBars.GetPressedMso('MinimizeRibbon')
    if (-not $folded) { $word.CommandBars.ExecuteMso('MinimizeRibbon') }
    Set-Content -LiteralPath $marker -Value @($full, $started, $folded, $win.DocumentMap) -Encoding UTF8
    "opened: $($doc.Name) (Word started here: $started)"
    exit 0
}

$word = Get-Word
if (-not $word) { throw 'Word is not running. Use -Open first.' }
if (-not (Test-Path -LiteralPath $marker)) { throw 'No document was opened by this script. Use -Open first.' }
$lines = Get-Content -LiteralPath $marker -Encoding UTF8
$full = $lines[0]; $wasFolded = ($lines[2] -eq 'True')
$doc = $null
foreach ($d in $word.Documents) { if ($d.FullName -eq $full) { $doc = $d } }
if (-not $doc) { throw "The document is not open any more: $full" }

if ($Close) {
    if ($lines.Count -gt 3) { $doc.ActiveWindow.DocumentMap = ($lines[3] -eq 'True') }
    if (-not $wasFolded -and $word.CommandBars.GetPressedMso('MinimizeRibbon')) { $word.CommandBars.ExecuteMso('MinimizeRibbon') }
    $doc.Close(0)                                          # wdDoNotSaveChanges
    if ($word.Documents.Count -eq 0) { $word.Quit(0) }     # nothing else open in this Word
    Remove-Item -LiteralPath $marker -Confirm:$false
    'closed'
    exit 0
}

$doc.Activate()
$win = $doc.ActiveWindow
$win.DocumentMap = [bool]$Nav
if ($Grid) {
    $c, $r = $Grid.Split('x') | ForEach-Object { [int]$_ }
    $win.View.Zoom.PageColumns = $c
    $win.View.Zoom.PageRows = $r
} elseif ($Zoom -gt 0) {
    $win.View.Zoom.PageColumns = 1
    $win.View.Zoom.PageRows = 1
    $win.View.Zoom.Percentage = $Zoom
} else {
    $win.View.Zoom.PageFit = 1                             # wdPageFitFullPage
}
if ($Heading -gt 0) {
    $n = 0; $target = $null
    foreach ($par in $doc.Paragraphs) {
        if ($par.OutlineLevel -le 2) { $n++; if ($n -eq $Heading) { $target = $par.Range; break } }
    }
    if (-not $target) { throw "The file has fewer than $Heading headings." }
    if ($Zoom -le 0) { $win.View.Zoom.PageColumns = 1; $win.View.Zoom.PageRows = 1; $win.View.Zoom.Percentage = 77 }
    $word.Selection.SetRange($target.Start, $target.Start)
    $win.ScrollIntoView($target, $true)
    $win.ActivePane.SmallScroll(0, 2)
    "heading ${Heading}: page $($target.Information(3)), zoom $($win.View.Zoom.Percentage)%"
    exit 0
}
if ($Page -gt 0) {
    [void]$word.Selection.GoTo(1, 1, $Page)                # wdGoToPage, wdGoToAbsolute
    $win.ScrollIntoView($word.Selection.Range, $true)
    $win.ActivePane.SmallScroll(0, 12)                     # up a little: the page header comes into view
    [void]$word.Selection.GoTo(1, 1, $Page)
    $word.Selection.Collapse(1)
}
"page $Page, zoom $($win.View.Zoom.Percentage)%"
