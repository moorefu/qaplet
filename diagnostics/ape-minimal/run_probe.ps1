param(
  [Parameter(Mandatory=$true)][string]$Executable,
  [string[]]$ArgumentList = @('--version'),
  [int]$TimeoutSeconds = 5,
  [string]$WorkingDirectory = (Split-Path -Parent $Executable),
  [string]$OutputJson = "$PSScriptRoot\logs\run.json"
)
$ErrorActionPreference = 'Stop'
$out = "$OutputJson.stdout"
$err = "$OutputJson.stderr"
Remove-Item $out,$err -ErrorAction SilentlyContinue
$p = Start-Process -FilePath $Executable -ArgumentList $ArgumentList -WorkingDirectory $WorkingDirectory -RedirectStandardOutput $out -RedirectStandardError $err -PassThru
$done = $p.WaitForExit($TimeoutSeconds * 1000)
try { $p.Refresh(); $sample = [pscustomobject]@{ cpu=$p.CPU; rss=$p.WorkingSet64; handles=$p.HandleCount; threads=$p.Threads.Count } } catch { $sample = $null }
if (-not $done) { Stop-Process -Id $p.Id -Force; $exit = $null } else { $exit = $p.ExitCode }
[pscustomobject]@{
  executable=$Executable; arguments=$ArgumentList; timeout_seconds=$TimeoutSeconds; timed_out=(-not $done); exit_code=$exit
  stdout=(Get-Content $out -Raw -ErrorAction SilentlyContinue); stderr=(Get-Content $err -Raw -ErrorAction SilentlyContinue); sample=$sample
} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $OutputJson