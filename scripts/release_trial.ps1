# SPDX-License-Identifier: MIT
$ErrorActionPreference = 'Stop'
if ($env:TRIAL_ENVIRONMENT -ne 'github-hosted' -or $env:RUNNER_OS -ne 'Windows') {
    throw 'Use only an ephemeral GitHub Windows runner.'
}
$profiles = @(Get-NetFirewallProfile -PolicyStore ActiveStore)
if ($profiles.Count -ne 3 -or @($profiles | Where-Object Enabled -ne True).Count) {
    throw 'Active firewall required'
}
$remote = @('0.0.0.0-126.255.255.255', '128.0.0.0-255.255.255.255', '::2-ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff')
function Confirm-Bytes($file, $expected) {
    $actual = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash
    if ($actual -ne $expected) { throw "$file differs from candidate ($actual)" }
    Write-Host "$actual $file"
}
function Invoke-Example($arguments, $exitCode, $stdout, $diagnostic) {
    $info = [Diagnostics.ProcessStartInfo]::new($image)
    $info.WorkingDirectory = $work
    $info.UseShellExecute = $false
    $info.RedirectStandardOutput = $info.RedirectStandardError = $info.RedirectStandardInput = $true
    $info.Environment.Clear()
    $info.Environment['SystemRoot'] = $env:SystemRoot
    foreach ($key in 'TEMP','TMP','HOME') { $info.Environment[$key] = $work }
    $info.Environment['PATH'] = ''
    foreach ($item in $arguments) { $info.ArgumentList.Add($item) }
    $child = [Diagnostics.Process]::Start($info)
    try {
        $child.StandardInput.Close()
        $out = $child.StandardOutput.ReadToEndAsync()
        $err = $child.StandardError.ReadToEndAsync()
        if (!$child.WaitForExit(15000)) { $child.Kill($true); throw 'Timed out' }
        Write-Host "exit=$($child.ExitCode) $($out.Result)$($err.Result)"
        if ($child.ExitCode -ne $exitCode -or $out.Result -cne $stdout -or $err.Result -cnotmatch $diagnostic) {
            throw 'Commander result mismatch'
        }
    } finally { $child.Dispose() }
}
Write-Host "Windows $([Environment]::OSVersion.Version) page=$([Environment]::SystemPageSize)"
foreach ($app in 'my-app.com','qaplet.com') {
    $root = Join-Path $env:RUNNER_TEMP ("Offline trial " + [guid]::NewGuid())
    $work = (New-Item -ItemType Directory -Path "$root/Work Area" -Force).FullName
    $bin = (New-Item -ItemType Directory -Path "$root/Delivery Folder").FullName
    $image = Join-Path $bin 'renamed app.com'
    Copy-Item -LiteralPath "supply/$app" -Destination $image
    $prefix = @()
    $digest = $env:APP_SHA
    if ($app -eq 'qaplet.com') {
        $digest = $env:CLI_SHA
        $package = Join-Path $bin 'app bundle.qjb'
        Copy-Item -LiteralPath 'supply/commander.qjb' -Destination $package
        Confirm-Bytes $package $env:QJB_SHA
        $prefix = @('run',$package,'--')
    }
    Confirm-Bytes $image $digest
    $name = 'Qaplet-' + [guid]::NewGuid()
    $null = New-NetFirewallRule -Name $name -DisplayName $name -Program $image -Profile Any -Enabled True `
        -Direction Outbound -Action Block -RemoteAddress $remote
    try {
        $rule = Get-NetFirewallRule -PolicyStore ActiveStore -Name $name
        $filter = $rule | Get-NetFirewallApplicationFilter
        $addresses = @(($rule | Get-NetFirewallAddressFilter).RemoteAddress)
        Write-Host "Outbound block $($filter.Program) $addresses"
        if ($rule.Direction -ne 'Outbound' -or $rule.Enabled -ne 'True' -or $rule.Action -ne 'Block' -or
            $rule.Profile -ne 'Any' -or $filter.Program -ne $image -or (Compare-Object $remote $addresses)) {
            throw 'Effective firewall rule differs'
        }
        if ($prefix.Count) {
            Invoke-Example @('--version') 0 "qaplet $env:TRIAL_VERSION (Embed SDK ABI 1)`n" '^$'
            $built = Join-Path $work 'rebuilt app.com'
            Invoke-Example @('compile',$package,'-o',$built) 0 '' '^$'
            Confirm-Bytes $built $env:APP_SHA
        }
        [IO.File]::WriteAllText("$work/my input.txt", "Hello Qaplet!`n")
        Invoke-Example ($prefix + @('-s','my input.txt','-o','upper case.txt')) 0 "converted`n" '^$'
        if ([IO.File]::ReadAllText("$work/upper case.txt") -cne "HELLO QAPLET!`n") { throw 'Output mismatch' }
        Invoke-Example ($prefix + '--version') 0 "1.0.0`n" '^$'
        Invoke-Example $prefix 1 '' 'required option'
        Invoke-Example ($prefix + @('-s','absent','-o','dest')) 2 '' 'ENOENT'
        if (Test-Path "$work/dest") { throw 'Unexpected output' }
        Confirm-Bytes $image $digest
        if ($prefix.Count) { Confirm-Bytes $package $env:QJB_SHA }
    } finally { Remove-NetFirewallRule -Name $name }
}
