$ErrorActionPreference = 'Stop'
$src = 'C:\Users\Посетитель\Desktop\Хардкодинг\Гермес-Установщик'
$zip = 'C:\Users\Посетитель\Desktop\Гермес-Установщик-v1.0.zip'
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path $src -DestinationPath $zip -CompressionLevel Optimal
Add-Type -AssemblyName System.IO.Compression.FileSystem
$z = [System.IO.Compression.ZipFile]::OpenRead($zip)
Write-Output ("Файлов в архиве: " + $z.Entries.Count)
$z.Entries | ForEach-Object { Write-Output $_.FullName }
$z.Dispose()
$info = Get-Item $zip
Write-Output ("Размер: " + [math]::Round($info.Length / 1KB, 1) + " КБ")
Write-Output ("Архив: " + $zip)
