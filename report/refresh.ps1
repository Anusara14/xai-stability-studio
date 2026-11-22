# Opens the generated report in Word, fills the table of contents, the lists of figures and tables and the
# caption numbers, saves it, and exports a PDF next to it for checking. Needs Microsoft Word.
param([string]$Docx = (Join-Path $PSScriptRoot "Final_Report.docx"))
$Docx = (Resolve-Path $Docx).Path
$Pdf = [IO.Path]::ChangeExtension($Docx, ".pdf")
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($Docx)
    $null = $doc.Fields.Update()
    foreach ($t in $doc.TablesOfContents) { $null = $t.Update() }
    foreach ($t in $doc.TablesOfFigures) { $null = $t.Update() }
    $null = $doc.Fields.Update()  # second pass: page numbers settle after the lists grow
    foreach ($t in $doc.TablesOfContents) { $null = $t.Update() }
    $doc.Save()
    $doc.ExportAsFixedFormat($Pdf, 17)  # 17 = PDF
    "pages: " + $doc.ComputeStatistics(2)
    $doc.Close()
} finally {
    $word.Quit()
}
