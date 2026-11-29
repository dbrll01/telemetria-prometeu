# Ensaio do enlace LoRa (protocolo do TCC) — LoRa PURO, sem LoRaWAN.
#
# Receptor: RoboCore IoT DevKit (COM4), módulo SMW-SX1276M0 em modo de teste "AT+RXTT"
#   (915,2 MHz, SF7, BW 125 kHz, sync word 0x12). Cada pacote com CRC físico válido gera
#   "RxDone size/rssi/snr"; CRC inválido gera "RXerror". O módulo NÃO entrega os bytes do
#   quadro, então Nrec = número de pacotes válidos recebidos na janela.
# Transmissor: protótipo (Black Pill). Transmite continuamente (~9,3 pacotes/s em SF7).
#
# MODOS
#   1) Bancada (protótipo na COM3): Nenv pelo contador tx= do log USB do protótipo.
#        monitor.ps1 -Seconds 60
#   2) Calibrar a taxa do transmissor (bancada, protótipo na COM3), antes de ir a campo:
#        monitor.ps1 -Calibrar [-Seconds 120]          -> grava taxa_tx.json
#   3) Ensaio de alcance (protótipo longe, sem COM3): Nenv = taxa calibrada x duração da janela.
#        monitor.ps1 -Distancia 250 [-Pacotes 200] [-Repeticoes 3] [-Obs "visada direta, antena 1,5 m"]
#      Para cada repetição: janela de Pacotes/taxa segundos, um CSV bruto por repetição
#      (ensaios\<dist>m_rep<k>_<data>.csv) e uma linha em ensaios\resumo_ensaios.csv.
#      TR = Nrec/Nenv (Equação 9 do TCC); perda = 100 - TR.
param(
  [int]$Seconds = 60, [switch]$Calibrar, [double]$Distancia = -1,
  [int]$Pacotes = 200, [int]$Repeticoes = 3, [string]$Obs = '',
  [string]$RxPort = 'COM4', [string]$TxPort = 'COM3', [long]$FreqHz = 915200000, [int]$SF = 7
)
$ErrorActionPreference = 'Stop'
$dir = Join-Path $PSScriptRoot 'ensaios'; New-Item -ItemType Directory -Force $dir | Out-Null
$taxaFile = Join-Path $PSScriptRoot 'taxa_tx.json'
$inv = [Globalization.CultureInfo]::InvariantCulture

function Open-Rx {
  $p = New-Object System.IO.Ports.SerialPort $RxPort,115200
  $p.DtrEnable = $false; $p.RtsEnable = $false; $p.Open()
  Start-Sleep -Milliseconds 300; [void]$p.ReadExisting()
  $p.Write("AT+TSTP`r"); Start-Sleep -Milliseconds 300
  $p.Write("AT+RXTT $FreqHz $SF 0`r"); Start-Sleep -Milliseconds 500; [void]$p.ReadExisting()
  return $p
}
function Close-Rx($p) { try { $p.Write("AT+TSTP`r"); Start-Sleep -Milliseconds 200 } catch {}; $p.Close() }

# Lê o log do protótipo: devolve pares (t_mcu em s, tx) de cada bloco de status.
$script:txBuf = ''; $script:lastT = $null
function Read-TxLog($p) {
  $out = @()
  $script:txBuf += $p.ReadExisting()
  while (($i = $script:txBuf.IndexOf("`n")) -ge 0) {
    $line = $script:txBuf.Substring(0, $i); $script:txBuf = $script:txBuf.Substring($i + 1)
    if ($line -match '^t=([\d.]+)s') { $script:lastT = [double]::Parse($matches[1], $inv) }
    elseif ($line -match 'radio: \S+ tx=(\d+)' -and $null -ne $script:lastT) {
      $out += [pscustomobject]@{ t = $script:lastT; tx = [long]$matches[1] }
    }
  }
  return $out
}

# Escuta o receptor até $until; grava cada evento no CSV; devolve contagens e listas.
function Listen-Rx($p, [datetime]$until, $csv, [scriptblock]$onTick) {
  $r = [pscustomobject]@{ ok = 0; err = 0; rssi = (New-Object System.Collections.Generic.List[int]); snr = (New-Object System.Collections.Generic.List[int]) }
  $buf = ''
  while ((Get-Date) -lt $until) {
    $buf += $p.ReadExisting()
    while (($i = $buf.IndexOf("`n")) -ge 0) {
      $line = $buf.Substring(0, $i).Trim(); $buf = $buf.Substring($i + 1)
      $now = (Get-Date).ToString('o')
      if ($line -match 'RxDone size (\d+) rssi (-?\d+) snr (-?\d+)') {
        $r.ok++; $r.rssi.Add([int]$matches[2]); $r.snr.Add([int]$matches[3])
        if ($csv) { $csv.WriteLine("$now,RxDone,$($matches[1]),$($matches[2]),$($matches[3])") }
      } elseif ($line -match 'RXerror|RXST error') {
        $r.err++; if ($csv) { $csv.WriteLine("$now,RXerror,,,") }
      }
    }
    if ($onTick) { & $onTick $r | Out-Host }      # progresso vai para a tela, não para o retorno
    Start-Sleep -Milliseconds 20
  }
  return $r
}

function Stats($l) { if ($l.Count) { $m = $l | Measure-Object -Average -Minimum -Maximum; return @($m.Minimum, $m.Average, $m.Maximum) } else { return @($null, $null, $null) } }
function New-Csv($path) { $w = New-Object System.IO.StreamWriter($path, $false, [Text.Encoding]::UTF8); $w.WriteLine('t_pc_iso,evento,tamanho_B,rssi_dBm,snr_dB'); return $w }

# ---------------- modo 2: calibrar ----------------
if ($Calibrar) {
  $tx = New-Object System.IO.Ports.SerialPort $TxPort,115200; $tx.DtrEnable = $true; $tx.Open()
  "Calibrando a taxa do transmissor por $Seconds s (log do protótipo em $TxPort)..."
  $first = $null; $last = $null; $tEnd = (Get-Date).AddSeconds($Seconds)
  while ((Get-Date) -lt $tEnd) { foreach ($s in (Read-TxLog $tx)) { if ($null -eq $first) { $first = $s }; $last = $s }; Start-Sleep -Milliseconds 100 }
  $tx.Close()
  if ($null -eq $first -or $last.t -le $first.t) { throw "Sem log do transmissor em $TxPort (o terminal precisa de DTR; o protótipo está ligado?)" }
  $rate = ($last.tx - $first.tx) / ($last.t - $first.t)
  $obj = [ordered]@{ taxa_pacotes_por_s = [math]::Round($rate, 4); pacotes = $last.tx - $first.tx; segundos_mcu = [math]::Round($last.t - $first.t, 3)
                     data = (Get-Date).ToString('s'); sf = $SF; freq_hz = $FreqHz; obs = 'relógio do STM32 (HSE 25 MHz)' }
  $obj | ConvertTo-Json | Set-Content -Encoding UTF8 $taxaFile
  "Taxa do transmissor: {0:N4} pacotes/s ({1} pacotes em {2:N1} s de relógio do MCU) -> {3}" -f $rate, $obj.pacotes, $obj.segundos_mcu, $taxaFile
  "Janela de $Pacotes pacotes = {0:N2} s" -f ($Pacotes / $rate)
  exit 0
}

# ---------------- modo 3: ensaio de alcance ----------------
if ($Distancia -ge 0) {
  if (-not (Test-Path $taxaFile)) { throw "Falta taxa_tx.json: rode antes  monitor.ps1 -Calibrar  com o protótipo na $TxPort." }
  $cal = Get-Content $taxaFile -Raw | ConvertFrom-Json
  $rate = [double]$cal.taxa_pacotes_por_s; $janela = $Pacotes / $rate
  $resumo = Join-Path $dir 'resumo_ensaios.csv'
  if (-not (Test-Path $resumo)) { 'data,distancia_m,repeticao,janela_s,Nenv,Nrec,erros_crc,TR_pct,perda_pct,rssi_min,rssi_med,rssi_max,snr_min,snr_med,snr_max,taxa_tx,obs' | Set-Content -Encoding UTF8 $resumo }
  "Ensaio de alcance: distância $Distancia m | $Repeticoes repetições de $Pacotes pacotes | taxa calibrada {0:N4}/s ({1}) | janela {2:N2} s" -f $rate, $cal.data, $janela
  $rx = Open-Rx
  try {
    for ($k = 1; $k -le $Repeticoes; $k++) {
      $stamp = '{0:yyyyMMdd_HHmmss}' -f (Get-Date)
      $csvPath = Join-Path $dir ("{0}m_rep{1}_{2}.csv" -f $Distancia, $k, $stamp)
      $w = New-Csv $csvPath
      [void]$rx.ReadExisting()
      $t0 = Get-Date; $script:nextTick = $t0.AddSeconds(5); $script:rep = $k
      $r = Listen-Rx $rx $t0.AddSeconds($janela) $w { param($r) if ((Get-Date) -ge $script:nextTick) { "   rep {0}: {1,4} recebidos, {2} erros" -f $script:rep, $r.ok, $r.err; $script:nextTick = $script:nextTick.AddSeconds(5) } }
      $w.Close()
      $nEnv = [math]::Round($janela * $rate); $tr = 100.0 * $r.ok / $nEnv
      $rs = Stats $r.rssi; $sn = Stats $r.snr
      $fmt = { param($v) if ($null -eq $v) { '' } else { ([double]$v).ToString('0.0', $inv) } }
      $line = @((Get-Date).ToString('s'), $Distancia.ToString($inv), $k, $janela.ToString('0.00', $inv), $nEnv, $r.ok, $r.err,
                $tr.ToString('0.00', $inv), (100 - $tr).ToString('0.00', $inv), (& $fmt $rs[0]), (& $fmt $rs[1]), (& $fmt $rs[2]),
                (& $fmt $sn[0]), (& $fmt $sn[1]), (& $fmt $sn[2]), $rate.ToString('0.0000', $inv), ('"' + $Obs.Replace('"', "'") + '"')) -join ','
      Add-Content -Encoding UTF8 $resumo $line
      "rep {0}: Nenv {1}  Nrec {2}  erros {3}  TR {4:N2} %  RSSI medio {5:N1} dBm  SNR medio {6:N1} dB  -> {7}" -f $k, $nEnv, $r.ok, $r.err, $tr, $rs[1], $sn[1], (Split-Path $csvPath -Leaf)
    }
  } finally { Close-Rx $rx }
  "Resumo acumulado: $resumo"
  exit 0
}

# ---------------- modo 1: bancada ----------------
$csvPath = Join-Path $dir ('bancada_{0:yyyyMMdd_HHmmss}.csv' -f (Get-Date)); $w = New-Csv $csvPath
$rx = Open-Rx
$tx = $null; if ($TxPort) { $tx = New-Object System.IO.Ports.SerialPort $TxPort,115200; $tx.DtrEnable = $true; $tx.Open() }
"Bancada: $Seconds s | receptor $RxPort (AT+RXTT $FreqHz SF$SF BW125) | transmissor $(if ($TxPort) { $TxPort } else { '-' })"
$first = $null; $last = $null; $okFirst = 0; $okLast = 0; $errFirst = 0; $errLast = 0
$script:nextTick = (Get-Date).AddSeconds(5); $t0 = Get-Date
try {
  $r = Listen-Rx $rx (Get-Date).AddSeconds($Seconds) $w {
    param($r)
    if ($tx) { foreach ($s in (Read-TxLog $tx)) { if ($null -eq $script:first) { $script:first = $s; $script:okFirst = $r.ok; $script:errFirst = $r.err }; $script:last = $s; $script:okLast = $r.ok; $script:errLast = $r.err } }
    if ((Get-Date) -ge $script:nextTick) { "{0,5:N0} s | recebidos {1,5} | erros {2,3}" -f ((Get-Date) - $t0).TotalSeconds, $r.ok, $r.err; $script:nextTick = $script:nextTick.AddSeconds(5) }
  }
} finally { $w.Close(); Close-Rx $rx; if ($tx) { $tx.Close() } }

$rs = Stats $r.rssi; $sn = Stats $r.snr
""
"=== resumo ==="
"pacotes validos (RxDone) : $($r.ok) em $Seconds s ({0:N2}/s) | erros de CRC: $($r.err)" -f ($r.ok / $Seconds)
if ($r.ok) { "RSSI (dBm): min {0} / media {1:N1} / max {2}   SNR (dB): min {3} / media {4:N1} / max {5}" -f $rs[0], $rs[1], $rs[2], $sn[0], $sn[1], $sn[2] }
if ($null -ne $script:first -and $script:last.tx -gt $script:first.tx) {
  $nEnv = $script:last.tx - $script:first.tx; $nRec = $script:okLast - $script:okFirst
  "Nenv (tx= do protótipo) {0} | Nrec {1} | erros {2} | TR {3:N2} % | taxa do transmissor {4:N4}/s" -f $nEnv, $nRec, ($script:errLast - $script:errFirst), (100.0 * $nRec / $nEnv), ($nEnv / ($script:last.t - $script:first.t))
}
"CSV: $csvPath"
