param(
    [Parameter(Mandatory=$true)][string]$Docx,
    [string]$Pdf = ""
)

# Сохраняйте этот файл в UTF-8 с BOM, если добавляете кириллицу.
$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $Docx)) {
    throw "DOCX не найден: $Docx"
}
if ([string]::IsNullOrWhiteSpace($Pdf)) {
    $Pdf = [System.IO.Path]::ChangeExtension($Docx, ".pdf")
}
$pdfDir = [System.IO.Path]::GetDirectoryName($Pdf)
if ($pdfDir -and -not (Test-Path -LiteralPath $pdfDir)) {
    New-Item -ItemType Directory -Force -Path $pdfDir | Out-Null
}

$word = $null
$doc = $null
try {
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $word.AutomationSecurity = 3   # msoAutomationSecurityForceDisable

    # ReadOnly = $false, чтобы сохранить обновлённое оглавление в DOCX
    $doc = $word.Documents.Open($Docx, $false, $false)
    $doc.Fields.Update() | Out-Null
    if ($doc.TablesOfContents.Count -gt 0) {
        $doc.TablesOfContents.Item(1).Update() | Out-Null
    }
    $doc.Save()
    $doc.ExportAsFixedFormat($Pdf, 17)   # wdExportFormatPDF
    $doc.Close($false)
    Write-Output "PDF: $Pdf"
}
catch {
    Write-Error ("Не удалось экспортировать PDF через Word: " + $_.Exception.Message)
    Write-Output "Если Word недоступен, используйте LibreOffice:"
    Write-Output ('  soffice --headless --convert-to pdf --outdir "' + $pdfDir + '" "' + $Docx + '"')
    exit 1
}
finally {
    if ($doc -ne $null) {
        try { [System.Runtime.InteropServices.Marshal]::ReleaseComObject($doc) | Out-Null } catch {}
    }
    if ($word -ne $null) {
        try { $word.Quit() } catch {}
        try { [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null } catch {}
    }
}
