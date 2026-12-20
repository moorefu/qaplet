$ErrorActionPreference='Stop'
$root=Join-Path $PSScriptRoot 'official-ape-windows'
Remove-Item -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $root | Out-Null
$artifact=Join-Path $PSScriptRoot 'cosmo-ape-update\diagnostics\ape-minimal\out\official-hello.com'
$cases=@(
 @{name='clean-first';dir=(Join-Path $root 'clean-first')},
 @{name='same-dir-repeat';dir=(Join-Path $root 'same-dir-repeat')},
 @{name='clean-copy';dir=(Join-Path $root 'clean-copy')},
 @{name='space-path';dir=(Join-Path $root 'path with spaces')},
 @{name='unicode-path';dir=(Join-Path $root (([char]0x4e2d)+([char]0x6587)+([char]0x6d4b)+([char]0x8bd5)))},
 @{name='readonly-dir';dir=(Join-Path $root 'readonly-dir')}
)
foreach($c in $cases){New-Item -ItemType Directory -Force -Path $c.dir|Out-Null;Copy-Item -LiteralPath $artifact -Destination (Join-Path $c.dir 'official-hello.com') -Force}
$rows=[System.Collections.Generic.List[object]]::new()
function Invoke-One([string]$name,[string]$dir,[int]$repeat,[string]$mode='powershell'){
 $exe=Join-Path $dir 'official-hello.com';$out=Join-Path $dir ("stdout-$repeat.txt");$err=Join-Path $dir ("stderr-$repeat.txt");$sw=[Diagnostics.Stopwatch]::StartNew()
 if($mode -eq 'cmd'){$p=Start-Process -FilePath 'cmd.exe' -ArgumentList '/c',("`"$exe`"") -WorkingDirectory $dir -RedirectStandardOutput $out -RedirectStandardError $err -PassThru}else{$p=Start-Process -FilePath $exe -WorkingDirectory $dir -RedirectStandardOutput $out -RedirectStandardError $err -PassThru}
 $samples=[System.Collections.Generic.List[object]]::new();$timedOut=$false
 while(-not $p.HasExited -and $sw.Elapsed.TotalSeconds -lt 30){Start-Sleep -Milliseconds 500;try{$q=Get-Process -Id $p.Id -ErrorAction Stop;$samples.Add([pscustomobject]@{t_ms=[int]$sw.Elapsed.TotalMilliseconds;cpu_s=$q.CPU;rss=$q.WorkingSet64;handles=$q.Handles;threads=$q.Threads.Count})}catch{}}
 if(-not $p.HasExited){$timedOut=$true;Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue};$sw.Stop();$samples|Export-Csv -NoTypeInformation (Join-Path $dir ("samples-$repeat.csv"));$exit=$null;if(-not $timedOut){$exit=$p.ExitCode}
 $rows.Add([pscustomobject]@{name=$name;repeat=$repeat;mode=$mode;timed_out=$timedOut;exit_code=$exit;elapsed_ms=[int]$sw.Elapsed.TotalMilliseconds;stdout=(Get-Content -Raw $out -ErrorAction SilentlyContinue);stderr=(Get-Content -Raw $err -ErrorAction SilentlyContinue);last=($samples|Select-Object -Last 1)})
}
Invoke-One 'clean-first' $cases[0].dir 1
Invoke-One 'same-dir-repeat' $cases[1].dir 1;Invoke-One 'same-dir-repeat' $cases[1].dir 2;Invoke-One 'same-dir-repeat' $cases[1].dir 3
Invoke-One 'clean-copy' $cases[2].dir 1
Invoke-One 'space-path' $cases[3].dir 1
Invoke-One 'unicode-path' $cases[4].dir 1
Set-ItemProperty -LiteralPath $cases[5].dir -Name IsReadOnly -Value $true -ErrorAction SilentlyContinue;Invoke-One 'readonly-dir' $cases[5].dir 1
Invoke-One 'cmd-clean-copy' $cases[2].dir 2 'cmd'
$rows|ConvertTo-Json -Depth 8|Set-Content -Encoding UTF8 (Join-Path $root 'results.json');$rows|Format-List
