$ErrorActionPreference = 'Stop'
$root = Join-Path $PSScriptRoot 'ape-probe2'
Remove-Item -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $root | Out-Null
$artifact = Join-Path $PSScriptRoot 'ape-minimal-wsl\probe2-zipos.com'
$cases = @(
  @{ Name='clean-first'; Dir=(Join-Path $root 'clean-first') },
  @{ Name='clean-copy'; Dir=(Join-Path $root 'clean-copy') },
  @{ Name='space-path'; Dir=(Join-Path $root 'path with spaces') },
  @{ Name='unicode-path'; Dir=(Join-Path $root '路径-测试') },
  @{ Name='readonly-dir'; Dir=(Join-Path $root 'readonly-dir') }
)
foreach ($c in $cases) { New-Item -ItemType Directory -Force -Path $c.Dir | Out-Null; Copy-Item -LiteralPath $artifact -Destination (Join-Path $c.Dir 'probe2-zipos.com') -Force }
$results = [System.Collections.Generic.List[object]]::new()
function Invoke-Probe([string]$name,[string]$dir,[int]$repeat) {
  $exe = Join-Path $dir 'probe2-zipos.com'
  $out = Join-Path $dir ("stdout-$repeat.txt")
  $err = Join-Path $dir ("stderr-$repeat.txt")
  $sw = [Diagnostics.Stopwatch]::StartNew()
  $p = Start-Process -FilePath $exe -WorkingDirectory $dir -RedirectStandardOutput $out -RedirectStandardError $err -PassThru
  $samples = [System.Collections.Generic.List[object]]::new()
  $timedOut = $false
  while (-not $p.HasExited -and $sw.Elapsed.TotalSeconds -lt 30) {
    Start-Sleep -Milliseconds 500
    try { $q = Get-Process -Id $p.Id -ErrorAction Stop; $samples.Add([pscustomobject]@{ t_ms=[int]$sw.Elapsed.TotalMilliseconds; cpu_s=$q.CPU; rss=$q.WorkingSet64; handles=$q.Handles; threads=$q.Threads.Count }) } catch {}
  }
  if (-not $p.HasExited) { $timedOut=$true; Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue }
  $sw.Stop(); $p.Refresh()
  $exit = if ($timedOut) { $null } else { $p.ExitCode }
  $samples | Export-Csv -NoTypeInformation -Path (Join-Path $dir ("samples-$repeat.csv"))
  $results.Add([pscustomobject]@{ name=$name; repeat=$repeat; dir=$dir; timed_out=$timedOut; exit_code=$exit; elapsed_ms=[int]$sw.Elapsed.TotalMilliseconds; stdout=(Get-Content -Raw -LiteralPath $out -ErrorAction SilentlyContinue); stderr=(Get-Content -Raw -LiteralPath $err -ErrorAction SilentlyContinue); sample_count=$samples.Count; last_sample=($samples | Select-Object -Last 1) })
}
Invoke-Probe 'clean-first' $cases[0].Dir 1
Copy-Item -LiteralPath (Join-Path $cases[0].Dir 'probe2-zipos.com') -Destination (Join-Path $cases[1].Dir 'probe2-zipos.com') -Force
Invoke-Probe 'clean-copy' $cases[1].Dir 1
Invoke-Probe 'clean-copy' $cases[1].Dir 2
Invoke-Probe 'clean-copy' $cases[1].Dir 3
Invoke-Probe 'space-path' $cases[2].Dir 1
Invoke-Probe 'unicode-path' $cases[3].Dir 1
Set-ItemProperty -LiteralPath $cases[4].Dir -Name IsReadOnly -Value $true -ErrorAction SilentlyContinue
Invoke-Probe 'readonly-dir' $cases[4].Dir 1
$results | ConvertTo-Json -Depth 7 | Set-Content -Encoding UTF8 (Join-Path $root 'results.json')
$results | Select-Object name,repeat,timed_out,exit_code,elapsed_ms,stdout,stderr,sample_count,last_sample | Format-List
