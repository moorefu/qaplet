$ErrorActionPreference = 'Stop'
$base = Split-Path -Parent $MyInvocation.MyCommand.Path
$outDir = Join-Path $base 'out'
$logDir = Join-Path $base 'logs'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$rows = @()
foreach ($probe in @(@{name='probe1-hello'; file='probe1-hello.com'}, @{name='probe3-quickjs-eval'; file='probe3-quickjs-eval.com'})) {
  $path = Join-Path $outDir $probe.file
  $stdoutPath = Join-Path $logDir ($probe.name + '.stdout')
  $stderrPath = Join-Path $logDir ($probe.name + '.stderr')
  Remove-Item -LiteralPath $stdoutPath,$stderrPath -Force -ErrorAction SilentlyContinue
  $sw = [Diagnostics.Stopwatch]::StartNew()
  $process = Start-Process -FilePath $path -WorkingDirectory $base -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -PassThru
  $exited = $process.WaitForExit(30000)
  $sample = [ordered]@{name=$probe.name; file=$path; exited=$exited; exit_code=$null; elapsed_ms=$null; cpu_seconds=$null; rss_bytes=$null; handles=$null; threads=$null}
  $sample.elapsed_ms = $sw.ElapsedMilliseconds
  try { $process.Refresh(); $sample.cpu_seconds = $process.TotalProcessorTime.TotalSeconds; $sample.rss_bytes = $process.WorkingSet64; $sample.handles = $process.HandleCount; $sample.threads = $process.Threads.Count } catch {}
  if (-not $exited) { Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue; $process.WaitForExit() }
  else { $sample.exit_code = $process.ExitCode }
  $sample.stdout = Get-Content -Raw $stdoutPath -ErrorAction SilentlyContinue
  $sample.stderr = Get-Content -Raw $stderrPath -ErrorAction SilentlyContinue
  $rows += [pscustomobject]$sample
}
$rows | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $logDir 'minimal-probes.json') -Encoding UTF8
$rows | ConvertTo-Json -Depth 5
