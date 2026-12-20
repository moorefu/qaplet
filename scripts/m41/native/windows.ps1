# SPDX-License-Identifier: MIT
param([Parameter(Mandatory)][string]$OutputDir)
$ErrorActionPreference = "Stop"
$dir = (Resolve-Path -LiteralPath $OutputDir).Path
$exe = Join-Path $dir "r3.exe"
$csv = Join-Path $dir "windows.csv"
$expected = (Get-Content -LiteralPath "$dir/binary.sha256" -Raw).Trim()
$arch = [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture
if ($env:OS -ne "Windows_NT" -or $arch -ne "X64") { throw "Expected Windows x64" }
Write-Output "$([System.Environment]::OSVersion.VersionString) $arch"
function Confirm-R3Binary {
    $hash = (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant()
    if ("$hash  r3.exe" -cne $expected) { throw "Ubuntu binary digest mismatch" }
    Write-Output "Verified $hash  $exe"
}
Confirm-R3Binary
$process = Start-Process -FilePath $exe -WorkingDirectory $dir -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput $csv -RedirectStandardError "$dir/windows.stderr"
if (!$process.WaitForExit(60000)) {
    $process.Kill()
    throw "R3 exceeded 60 seconds"
}
$process.WaitForExit()
if ($process.ExitCode -ne 0) {
    Get-Content -LiteralPath "$dir/windows.stderr"
    throw "R3 exit $($process.ExitCode)"
}
Confirm-R3Binary
$hash = (Get-FileHash -LiteralPath $csv -Algorithm SHA256).Hash.ToLowerInvariant()
"$hash  windows.csv" | Set-Content -LiteralPath "$dir/windows.sha256" -Encoding ascii
Write-Output "$hash  windows.csv"
