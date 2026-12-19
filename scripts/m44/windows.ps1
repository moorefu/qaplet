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
$root = (New-Item -ItemType Directory -Path (Join-Path $env:RUNNER_TEMP ("Preview offline " + [guid]::NewGuid()))).FullName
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
    return @{
        program = $filter.Program
        enabled = ($rule.Enabled -eq 'True')
        direction = [string]$rule.Direction
        action = [string]$rule.Action
        profile = [string]$rule.Profile
        remote_address = $addresses
    }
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
        return $out.Result.Replace("`r`n","`n") -replace "`n\z", ""
    } finally { $child.Dispose() }
}
function Get-PreviewDigest($File, $CompareSupply) {
    $hash = (Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($CompareSupply -and $hash -ne (Get-FileHash -LiteralPath (Join-Path $supply (Split-Path $File -Leaf))).Hash) {
        throw "Ubuntu identity mismatch for $File"
    }
    return $hash
}

function New-PreviewPackage($App) {
    $source = Join-Path $work 'source'
    if ($App -eq 'local-service') {
        Copy-Item -LiteralPath 'examples/local-service' -Destination $source -Recurse
    } else {
        $null = New-Item -ItemType Directory -Path $source
        if ($App -eq 'connected-local') {
            Copy-Item -LiteralPath 'examples/connected-local.mjs' -Destination "$source/main.mjs"
        } else {
            [IO.File]::WriteAllText("$source/main.mjs", "console.log('offline ok');")
        }
    }
    $null = Invoke-PreviewImage $cli @('pack','source','-o',"$App.qjb")
    $inspection = (Invoke-PreviewImage $cli @('inspect',"$App.qjb",'--json')) | ConvertFrom-Json
    if (!$inspection) { throw "Missing inspection for $App" }
    $null = Invoke-PreviewImage $cli @('verify',"$App.qjb",'--portable')
    $null = Invoke-PreviewImage $cli @('compile',"$App.qjb",'-o',"$App.com")
    if ((Resolve-Path -LiteralPath $source).Path -ne $source) { throw 'Unexpected staging path' }
    Remove-Item -LiteralPath $source -Recurse -Force
    if (Test-Path -LiteralPath $source) { throw 'Source still present' }
    return @{
        qjb_sha256 = Get-PreviewDigest "$work/$App.qjb" ($App -ne 'offline')
        ape_sha256 = Get-PreviewDigest "$work/$App.com" ($App -ne 'offline')
    }
}

$expected = [ordered]@{
    offline = 'offline ok'
    'connected-local' = "HTTP 200 hello, Qaplet`nSSE connected`nWebSocket echo"
    'local-service' = '4 clients: static, JSON, 404'
}
$done = @{}
try {
    foreach ($mode in 'outbound-any','loopback-only') {
        if ($mode -eq 'outbound-any') {
            $ranges = @('Any')
            $apps = @('offline')
        } else {
            $ranges = $outside
            $apps = @('connected-local','local-service')
        }
        $work = (New-Item -ItemType Directory -Path (Join-Path $root $mode)).FullName
        $cli = Join-Path $work 'qaplet-one.com'
        Copy-Item -LiteralPath "$supply/qaplet-one.com" -Destination $cli
        $trial = @{ cli_sha256 = Get-PreviewDigest $cli $true; rules = @{}; examples = @{} }
        $trial.rules.cli = Protect-PreviewImage $cli $ranges
        $trial.version = Invoke-PreviewImage $cli @('--version')
        if ($trial.version -cne 'qaplet 0.3.0-alpha.1 (Embed SDK ABI 1)') { throw 'Wrong ABI' }
        foreach ($app in $apps) {
            $result = New-PreviewPackage $app
            $image = Join-Path $work "$app.com"
            $trial.rules[$app] = Protect-PreviewImage $image $ranges
            $qjb = Invoke-PreviewImage $cli @('run',"$app.qjb")
            $ape = Invoke-PreviewImage $image @()
            if ($qjb -cne $expected[$app] -or $ape -cne $expected[$app]) { throw "$mode $app result" }
            $result.qjb_output = $qjb -split "`n"
            $result.ape_output = $ape -split "`n"
            $trial.examples[$app] = $result
        }
        $done[$mode] = $trial
    }
} finally {
    foreach ($name in $rules) { Remove-NetFirewallRule -Name $name }
}

$done | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $Evidence -Encoding utf8NoBOM
