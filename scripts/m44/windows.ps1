# SPDX-License-Identifier: MIT
# Run only on the disposable Windows verifier after manifest validation.
param([Parameter(Mandatory)][string] $Evidence)
$ErrorActionPreference = 'Stop'
if ($env:TRIAL_ENVIRONMENT -cne 'github-hosted' -or $env:RUNNER_OS -cne 'Windows') {
    throw 'Ephemeral hosted Windows runner required'
}
$profiles = @(Get-NetFirewallProfile -PolicyStore ActiveStore)
if ($profiles.Count -ne 3 -or @($profiles | Where-Object Enabled -ne True).Count) {
    throw 'All firewall profiles must be enabled'
}
$supply = (Resolve-Path 'out/network/combined').Path
$work = (New-Item -ItemType Directory -Path (Join-Path $env:RUNNER_TEMP ("Preview offline " + [guid]::NewGuid()))).FullName
$cli = Join-Path $work 'portable tool.com'
Copy-Item -LiteralPath "$supply/qaplet-one.com" -Destination $cli
$rules = [Collections.Generic.List[string]]::new()
$outside = @('0.0.0.0-126.255.255.255', '128.0.0.0-255.255.255.255', '::2-ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff')
function Protect-PreviewImage($File, $Ranges) {
    $File = (Get-Item -LiteralPath $File).FullName
    $name = 'Qaplet-' + [guid]::NewGuid()
    $null = New-NetFirewallRule -Name $name -DisplayName $name -Program $File -Profile Any -Enabled True `
        -Direction Outbound -Action Block -RemoteAddress $Ranges
    $rules.Add($name)
    $rule = Get-NetFirewallRule -PolicyStore ActiveStore -Name $name
    $filter = $rule | Get-NetFirewallApplicationFilter
    $addresses = @(($rule | Get-NetFirewallAddressFilter).RemoteAddress)
    if ($rule.Direction -ne 'Outbound' -or $rule.Action -ne 'Block' -or $rule.Enabled -ne 'True' -or
        $rule.Profile -ne 'Any' -or $filter.Program -ne $File -or (Compare-Object $Ranges $addresses)) {
        throw 'Missing active process block'
    }
    Write-Host "Active outbound block $File $addresses"
}
function Invoke-PreviewImage($File, $Argv) {
    $info = [Diagnostics.ProcessStartInfo]::new($File)
    $info.WorkingDirectory = $work
    $info.UseShellExecute = $false
    $info.RedirectStandardOutput = $info.RedirectStandardError = $info.RedirectStandardInput = $true
    $info.Environment.Clear()
    $info.Environment['SystemRoot'] = $env:SystemRoot
    foreach ($key in 'TEMP','TMP','HOME') { $info.Environment[$key] = $work }
    $info.Environment['PATH'] = ''
    foreach ($item in $Argv) { $info.ArgumentList.Add($item) }
    $child = [Diagnostics.Process]::Start($info)
    try {
        $child.StandardInput.Close()
        $out = $child.StandardOutput.ReadToEndAsync()
        $err = $child.StandardError.ReadToEndAsync()
        if (!$child.WaitForExit(15000)) { $child.Kill($true); throw 'Trial deadline' }
        if ($child.ExitCode) { throw "$File failed $($err.Result)" }
        return $out.Result.Trim().Replace("`r`n","`n")
    } finally { $child.Dispose() }
}
function Confirm-PreviewBytes($File, $Name) {
    if ((Get-FileHash -LiteralPath $File).Hash -ne (Get-FileHash -LiteralPath "$supply/$Name").Hash) {
        throw "Identity mismatch for $Name"
    }
}
Confirm-PreviewBytes $cli 'qaplet-one.com'
try {
    Protect-PreviewImage $cli @('Any')
    if ((Invoke-PreviewImage $cli @('--version')) -cne 'qaplet 0.3.0-alpha.1 (Embed SDK ABI 1)') {
        throw 'Wrong ABI'
    }
    $null = New-Item -ItemType Directory -Path "$work/offline"
    [IO.File]::WriteAllText("$work/offline/main.mjs", "console.log('offline ok');")
    $null = Invoke-PreviewImage $cli @('pack','offline','-o','offline.qjb')
    $null = (Invoke-PreviewImage $cli @('inspect','offline.qjb','--json')) | ConvertFrom-Json
    $null = Invoke-PreviewImage $cli @('verify','offline.qjb','--portable')
    $null = Invoke-PreviewImage $cli @('compile','offline.qjb','-o','offline.com')
    # The offline fixture is a single generated script.
    Protect-PreviewImage "$work/offline.com" @('Any')
    if ((Invoke-PreviewImage $cli @('run','offline.qjb')) -cne 'offline ok' -or
        (Invoke-PreviewImage "$work/offline.com" @()) -cne 'offline ok') { throw 'Offline result' }
    $done = @('outbound-any')
    Write-Host 'No application network use, outbound Any rule active. OS loopback exemptions may apply.'
    $loop = "$work/loopback tool.com"
    Copy-Item -LiteralPath $cli -Destination $loop
    Confirm-PreviewBytes $loop 'qaplet-one.com'
    Protect-PreviewImage $loop $outside
    foreach ($app in 'connected-local','local-service') {
        $expected = if ($app -eq 'local-service') { '4 clients: static, JSON, 404' }
                    else { "HTTP 200 hello, Qaplet`nSSE connected`nWebSocket echo" }
        Copy-Item -LiteralPath "$supply/$app.qjb" -Destination $work
        Confirm-PreviewBytes "$work/$app.qjb" "$app.qjb"
        $null = Invoke-PreviewImage $loop @('compile',"$app.qjb",'-o',"$app.com")
        Confirm-PreviewBytes "$work/$app.com" "$app.com"
        Protect-PreviewImage "$work/$app.com" $outside
        if ((Invoke-PreviewImage $loop @('run',"$app.qjb")) -cne $expected -or
            (Invoke-PreviewImage "$work/$app.com" @()) -cne $expected) { throw "$app loopback result" }
    }
    $done += 'loopback-only'
    Write-Host 'Connected Local and Local Service passed with loopback and blocked external addresses.'
} finally {
    foreach ($name in $rules) { Remove-NetFirewallRule -Name $name }
}

$done | ConvertTo-Json | Set-Content -LiteralPath $Evidence -Encoding utf8NoBOM
