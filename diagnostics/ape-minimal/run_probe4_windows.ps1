$ErrorActionPreference = 'Stop'
$root = Join-Path $PSScriptRoot 'ape-probe4'
Remove-Item -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $root | Out-Null
$artifact = Join-Path $PSScriptRoot 'm45-rebuild-current\run-50578143106\m45-rebuild-current\artifacts\qaplet.com'
$hash = (Get-FileHash -LiteralPath $artifact -Algorithm SHA256).Hash
$cases = @(
  @{ Name='clean-first'; Dir=(Join-Path $root 'clean-first') },
  @{ Name='clean-copy'; Dir=(Join-Path $root 'clean-copy') },
  @{ Name='space-path'; Dir=(Join-Path $root 'path with spaces') },
  @{ Name='readonly-dir'; Dir=(Join-Path $root 'readonly-dir') }
)
foreach ($c in $cases) { New-Item -ItemType Directory -Force -Path $c.Dir | Out-Null; Copy-Item -LiteralPath $artifact -Destination (Join-Path $c.Dir 'qaplet.com') -Force }
$results = [System.Collections.Generic.List[object]]::new()
function Invoke-Probe([string]$name,[string]$dir,[int]$repeat) {
  $exe = Join-Path $dir 'qaplet.com'; $out = Join-Path $dir ("stdout-$repeat.txt"); $err = Join-Path $dir ("stderr-$repeat.txt")
  $sw = [Diagnostics.Stopwatch]::StartNew(); $p = Start-Process -FilePath $exe -ArgumentList '--version' -WorkingDirectory $dir -RedirectStandardOutput $out -RedirectStandardError $err -PassThru
  $samples = [System.Collections.Generic.List[object]]::new(); $timedOut = $false
  while (-not $p.HasExited -and $sw.Elapsed.TotalSeconds -lt 30) { Start-Sleep -Milliseconds 500; try { $q=Get-Process -Id $p.Id -ErrorAction Stop; $samples.Add([pscustomobject]@{t_ms=[int]$sw.Elapsed.TotalMilliseconds;cpu_s=$q.CPU;rss=$q.WorkingSet64;handles=$q.Handles;threads=$q.Threads.Count}) } catch {} }
  if (-not $p.HasExited) { $timedOut=$true; Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue }
  $sw.Stop(); $samples | Export-Csv -NoTypeInformation -Path (Join-Path $dir ("samples-$repeat.csv"));
  $exitCode = $null; if (-not $timedOut) { $exitCode = $p.ExitCode }
  $results.Add([pscustomobject]@{name=$name;repeat=$repeat;timed_out=$timedOut;exit_code=$exitCode;elapsed_ms=[int]$sw.Elapsed.TotalMilliseconds;stdout=(Get-Content -Raw $out -ErrorAction SilentlyContinue);stderr=(Get-Content -Raw $err -ErrorAction SilentlyContinue);last_sample=($samples|Select-Object -Last 1)})
}
Invoke-Probe 'clean-first' $cases[0].Dir 1
Copy-Item -LiteralPath (Join-Path $cases[0].Dir 'qaplet.com') -Destination (Join-Path $cases[1].Dir 'qaplet.com') -Force
Invoke-Probe 'clean-copy' $cases[1].Dir 1; Invoke-Probe 'clean-copy' $cases[1].Dir 2; Invoke-Probe 'clean-copy' $cases[1].Dir 3
Invoke-Probe 'space-path' $cases[2].Dir 1
Set-ItemProperty -LiteralPath $cases[3].Dir -Name IsReadOnly -Value $true -ErrorAction SilentlyContinue; Invoke-Probe 'readonly-dir' $cases[3].Dir 1
[pscustomobject]@{artifact=$artifact;sha256=$hash;results=$results} | ConvertTo-Json -Depth 8 | Set-Content -Encoding UTF8 (Join-Path $root 'results.json')
$results | Format-List
