# Word file -> PDF through Microsoft Word itself (fields are updated first: table of contents, figure numbers,
# page numbers).
#
#   powershell -ExecutionPolicy Bypass -File <skill>\scripts\docx2pdf.ps1 -Docx docs\documentation.docx [-Pdf docs\documentation.pdf] [-NoSave]
#
# It starts its own invisible Word and closes only that one. Word windows you already have open are not touched:
# if the Word it gets back already holds other documents, it leaves that Word running.
# By default the .docx is saved once (so the updated table of contents is stored in the Word file too);
# -NoSave writes the PDF without touching the .docx. If anything fails, the document is closed WITHOUT saving.
param(
    [Parameter(Mandatory = $true)][string]$Docx,
    [string]$Pdf = "",
    [switch]$NoSave
)
$ErrorActionPreference = 'Stop'
$full = (Resolve-Path -LiteralPath $Docx).Path
if (-not $Pdf) { $Pdf = [System.IO.Path]::ChangeExtension($full, '.pdf') }
elseif (-not [System.IO.Path]::IsPathRooted($Pdf)) { $Pdf = Join-Path (Get-Location).Path $Pdf }

function Test-Locked([string]$path) {
    if (-not (Test-Path -LiteralPath $path)) { return $false }
    try { $s = [System.IO.File]::Open($path, 'Open', 'ReadWrite', 'None'); $s.Close(); return $false }
    catch { return $true }
}
if (Test-Locked $full) { throw "The Word file is open in another program. Close it first: $full" }
if (Test-Locked $Pdf) { throw "The PDF is open in another program. Close it first: $Pdf" }

$word = New-Object -ComObject Word.Application
$othersBefore = $word.Documents.Count          # 0 for a new instance
$word.Visible = $false
$word.DisplayAlerts = 0
$doc = $null
try {
    # ConfirmConversions=false, ReadOnly=false, AddToRecentFiles=false
    $doc = $word.Documents.Open($full, $false, $false, $false)
    foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
    [void]$doc.Fields.Update()
    foreach ($sec in $doc.Sections) {
        foreach ($f in $sec.Footers) { [void]$f.Range.Fields.Update() }
        foreach ($h in $sec.Headers) { [void]$h.Range.Fields.Update() }
    }
    if (-not $NoSave) { $doc.Save() }
    $doc.SaveAs2([ref]$Pdf, [ref]17)          # 17 = wdFormatPDF
    $doc.Close([ref]0)                        # 0 = wdDoNotSaveChanges
    $doc = $null
    "PDF written: $Pdf ($([Math]::Round((Get-Item -LiteralPath $Pdf).Length / 1KB)) KB)"
}
finally {
    if ($doc) { try { $doc.Close([ref]0) } catch { } }
    try {
        if ($othersBefore -eq 0 -and $word.Documents.Count -eq 0) { $word.Quit([ref]0) }
    } catch { }
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($word)
}
