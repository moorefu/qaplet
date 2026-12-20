$ErrorActionPreference='Stop'
$root=Join-Path $PSScriptRoot 'ape-probe4-unicode'
Remove-Item -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $root | Out-Null
$name = ([char]0x4e2d)+([char]0x6587)+([char]0x6d4b)+([char]0x8bd5)
$dir=Join-Path $root $name
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$artifact=Join-Path $PSScriptRoot 'm45-rebuild-current\run-50578143106\m45-rebuild-current\artifacts\qaplet.com'
$exe=Join-Path $dir 'qaplet.com'; Copy-Item -LiteralPath $artifact -Destination $exe -Force
$out=Join-Path $dir 'stdout.txt'; $err=Join-Path $dir 'stderr.txt'; $sw=[Diagnostics.Stopwatch]::StartNew(); $p=Start-Process -FilePath $exe -ArgumentList '--version' -WorkingDirectory $dir -RedirectStandardOutput $out -RedirectStandardError $err -PassThru; $samples=@(); while(-not $p.HasExited -and $sw.Elapsed.TotalSeconds -lt 30){Start-Sleep -Milliseconds 500; try{$q=Get-Process -Id $p.Id -ErrorAction Stop; $samples += [pscustomobject]@{t_ms=[int]$sw.Elapsed.TotalMilliseconds;cpu_s=$q.CPU;rss=$q.WorkingSet64;handles=$q.Handles;threads=$q.Threads.Count}}catch{}}; $timeout=$false; if(-not $p.HasExited){$timeout=$true;Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue}; $sw.Stop(); $samples|Export-Csv -NoTypeInformation (Join-Path $dir 'samples.csv'); [pscustomobject]@{dir=$dir;timeout=$timeout;elapsed_ms=[int]$sw.Elapsed.TotalMilliseconds;stdout=(Get-Content -Raw $out -ErrorAction SilentlyContinue);stderr=(Get-Content -Raw $err -ErrorAction SilentlyContinue);last=($samples|Select-Object -Last 1)}|ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 (Join-Path $root 'results.json'); Get-Content (Join-Path $root 'results.json')
