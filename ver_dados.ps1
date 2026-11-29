# Mostra ao vivo os dados do protótipo (log USB, COM3). Ctrl+C para sair.
# Comandos: digite scan, pinos, boot ou reset e Enter.
param([string]$Port = 'COM3')
$p = New-Object System.IO.Ports.SerialPort $Port,115200
$p.DtrEnable = $true                       # o firmware só envia com DTR ligado
$p.Open()
Write-Host "Lendo $Port (Ctrl+C para sair; digite um comando e Enter)" -ForegroundColor Cyan
$linha = ''
try {
  while ($true) {
    $s = $p.ReadExisting(); if ($s) { Write-Host -NoNewline $s }
    while ([Console]::KeyAvailable) {
      $k = [Console]::ReadKey($true)
      if ($k.Key -eq 'Enter') { $p.Write("$linha`r`n"); Write-Host "`n> $linha" -ForegroundColor Yellow; $linha = '' }
      elseif ($k.Key -eq 'Backspace') { if ($linha.Length) { $linha = $linha.Substring(0, $linha.Length - 1) } }
      else { $linha += $k.KeyChar }
    }
    Start-Sleep -Milliseconds 50
  }
} finally { $p.Close() }
