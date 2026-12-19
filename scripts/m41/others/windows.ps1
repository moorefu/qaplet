param([Parameter(Mandatory)][string] $OutDir, [switch] $Prefill)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $OutDir).Path
function Invoke-M41Probe([string] $name, [string] $digest) {
    $file = Join-Path "$root/bin" $name
    if ((Get-FileHash -LiteralPath $file).Hash -ne $digest) { throw "hash mismatch $name" }
    Write-Output "$name sha256=$digest"
    $p = [System.Diagnostics.Process]::new()
    $p.StartInfo.FileName = $file
    $p.StartInfo.WorkingDirectory = "$root/bin"
    $p.StartInfo.Arguments = '--external'
    $p.StartInfo.UseShellExecute = $false
    $p.StartInfo.CreateNoWindow = $true
    $p.StartInfo.RedirectStandardInput = $true
    $p.StartInfo.RedirectStandardOutput = $true
    $p.StartInfo.RedirectStandardError = $true
    $passed = $name -eq 'minimal.com'
    [void]$p.Start()
    try {
        $err = $p.StandardError.ReadToEndAsync()
        if ($Prefill -and !$passed) {
            $count = if ($name -in 'cares.com','both.com') { 6 } else { 4 }
            for ($i = 0; $i -lt $count; $i++) { $p.StandardInput.BaseStream.WriteByte(10) }
            $p.StandardInput.Close()
        }
        while ($true) {
            $read = $p.StandardOutput.ReadLineAsync()
            if (!$read.Wait(5000)) { throw "read timeout $name" }
            $line = $read.Result
            if ($null -eq $line) { break }
            if (!$Prefill -and $line -like 'sample *') {
                $p.Refresh()
                Write-Output "$line threads=$($p.Threads.Count) handles=$($p.HandleCount)"
                $p.StandardInput.BaseStream.WriteByte(10)
                $p.StandardInput.BaseStream.Flush()
            } else {
                Write-Output $line
                if ($line -like 'PASS *') { $passed = $true }
            }
        }
        if (!$p.WaitForExit(5000)) { throw "exit timeout $name" }
        if ($err.Result) { Write-Output $err.Result }
        Write-Output "exit=$($p.ExitCode)"
        if ($p.ExitCode -ne 0 -or !$passed) { throw "probe failed $name" }
        if ((Get-FileHash -LiteralPath $file).Hash -ne $digest) { throw "modified $name" }
    } finally {
        if (!$p.HasExited) { $p.Kill() }
        $p.Dispose()
    }
}
$log = if ($Prefill) { 'windows-prefill.log' } else { 'windows.log' }
& {
    [Environment]::OSVersion.VersionString
    [Runtime.InteropServices.RuntimeInformation]::OSArchitecture
    $failures = 0
    foreach ($line in Get-Content -LiteralPath "$root/raw/apes.sha256") {
        if ($line -notmatch '^([a-f0-9]{64})  ((both|cares|libev|minimal|poll)\.com)$') { throw "bad manifest" }
        try { Invoke-M41Probe $Matches[2] $Matches[1] }
        catch { Write-Output $_.ToString(); $failures++ }
    }
    if ($failures) { throw "$failures failed" }
} | Tee-Object -FilePath "$root/raw/$log"
