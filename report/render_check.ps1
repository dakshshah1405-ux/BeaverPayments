# Refresh fields (contents, figure/table lists, caption numbers) in Word, then export a PDF
# and contact sheets for a visual check.
# Works on a temp copy so a stray lock file or an open copy of the report can't block Word,
# and gives up after $TimeoutSec so a hidden Word dialog can't hang forever.
param([string]$Sheets = "$env:TEMP\clubledger_sheets", [int]$TimeoutSec = 180)
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$final = Join-Path $dir "BeaverPayments_Final_Report.docx"
$pdf = Join-Path $dir "BeaverPayments_Final_Report.pdf"
$work = Join-Path $env:TEMP ("clubledger_" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force $work | Out-Null
$tmpDocx = Join-Path $work "report.docx"
$tmpPdf = Join-Path $work "report.pdf"
Copy-Item $final $tmpDocx

$before = @(Get-Process WINWORD -ErrorAction SilentlyContinue | ForEach-Object Id)
$job = Start-Job -ArgumentList $tmpDocx, $tmpPdf -ScriptBlock {
  param($d, $p)
  $word = New-Object -ComObject Word.Application
  $word.Visible = $false
  $word.DisplayAlerts = 0
  try {
    $doc = $word.Documents.Open($d, $false, $false, $false)
    $doc.Fields.Update() | Out-Null
    foreach ($t in $doc.TablesOfContents) { $t.Update() | Out-Null }
    foreach ($t in $doc.TablesOfFigures) { $t.Update() | Out-Null }
    $doc.Save()
    $doc.ExportAsFixedFormat($p, 17)
    "pages: " + $doc.ComputeStatistics(2)
    $doc.Close($false)
  } finally { $word.Quit() }
}
if (Wait-Job $job -Timeout $TimeoutSec) {
  Receive-Job $job
  Copy-Item $tmpDocx $final -Force
  Copy-Item $tmpPdf $pdf -Force
  New-Item -ItemType Directory -Force $Sheets | Out-Null
  python -W ignore (Join-Path $dir "contact_sheets.py") $pdf $Sheets
} else {
  "TIMEOUT: Word did not finish in $TimeoutSec s; stopping the hidden Word started by this script."
  Stop-Job $job
  Get-Process WINWORD -ErrorAction SilentlyContinue | Where-Object { $before -notcontains $_.Id -and -not $_.MainWindowTitle } | Stop-Process -Force
}
Remove-Job $job -Force
Remove-Item -Recurse -Force $work -ErrorAction SilentlyContinue
