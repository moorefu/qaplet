param([Parameter(Mandatory)][string]$OutputDir)
$ErrorActionPreference = "Stop"
$OutputDir = (Resolve-Path -LiteralPath $OutputDir).Path
[Environment]::OSVersion.VersionString
[System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture
$failures = 0
foreach ($name in 'minimal.exe','raw.exe','event.exe','uv_poll.exe','uv_tcp.exe','iocp.exe') {
    $Bin = if ($name -eq 'iocp.exe') { "$OutputDir/windows-only" } else { "$OutputDir/bin" }
    $entry = Get-Content -LiteralPath "$Bin/sha256" | Where-Object { ($_ -split '\s+')[1] -eq $name }
    $hash = ($entry -split '\s+')[0]
    $path = Join-Path $Bin $name
    if ((Get-FileHash -LiteralPath $path).Hash -ne $hash) { throw "hash $name" }
    "$hash $name"
    $p = [Diagnostics.Process]::new()
    $p.StartInfo.FileName = $path
    $p.StartInfo.WorkingDirectory = $Bin
    $p.StartInfo.UseShellExecute = $false
    $p.StartInfo.CreateNoWindow = $true
    $p.StartInfo.RedirectStandardInput = $true
    $p.StartInfo.RedirectStandardOutput = $true
    $p.StartInfo.RedirectStandardError = $true
    $p.StartInfo.Arguments = '--sample'
    $null = $p.Start()
    $err = $p.StandardError.ReadToEndAsync()
    $passed = $name -eq 'minimal.exe'
    $watch = [Diagnostics.Stopwatch]::StartNew()
    try {
        while ($true) {
            $read = $p.StandardOutput.ReadLineAsync()
            if (!$read.Wait([Math]::Max(1,10000 - [int]$watch.ElapsedMilliseconds))) {
                throw 'timeout'
            }
            $line = $read.Result
            if ($null -eq $line) { break }
            $line
            if ($line.StartsWith('phase ')) {
                $p.Refresh()
                "handles=$($p.HandleCount) threads=$($p.Threads.Count)"
                $p.StandardInput.BaseStream.WriteByte(120)
                $p.StandardInput.BaseStream.Flush()
            }
            if ($line -eq 'PASS rounds=3' -or ($name -eq 'iocp.exe' -and $line -like 'PASS native*')) { $passed = $true }
        }
        if (!$p.WaitForExit(2000)) { throw 'timeout' }
        if (!$passed -or $p.ExitCode -ne 0) { $failures++ }
    } catch {
        $_.Exception.Message
        $failures++
    } finally {
        if (!$p.HasExited) { $p.Kill(); $p.WaitForExit() }
        $err.Result
        "exit=$($p.ExitCode)"
        $p.Dispose()
    }
    if ((Get-FileHash -LiteralPath $path).Hash -ne $hash) { throw "changed $name" }
}
if ($failures) { throw "$failures probes failed" }
