# SPDX-License-Identifier: MIT
# Run only on the disposable Windows verifier after manifest validation.
param(
    [string] $Evidence,
    [switch] $CleanupOnly,
    [switch] $TrialWorker
)
$clock = [Diagnostics.Stopwatch]::StartNew()
$ErrorActionPreference = 'Stop'
if ($env:TRIAL_ENVIRONMENT -cne 'github-hosted' -or $env:RUNNER_OS -cne 'Windows') {
    throw 'Ephemeral hosted Windows runner required'
}
$trialId = $env:NETWORK_TRIAL_ID
if ($trialId -cnotmatch '\A[0-9a-f]{12}4[0-9a-f]{3}[89ab][0-9a-f]{15}\z') {
    throw 'Expected NETWORK_TRIAL_ID from uuid4().hex'
}
$plans = [ordered]@{
    'outbound-any' = @('offline')
    'loopback-only' = @('connected-local', 'local-service')
}

# Derive every name before creation. A retry needs no state from the failed process.
$names = @{}
foreach ($mode in $plans.Keys) {
    foreach ($key in @('cli') + $plans[$mode]) {
        $names["$mode-$key"] = "Qaplet-$trialId-$mode-$key"
    }
}
function Remove-PreviewRules {
    $failed = @()
    $owned = Get-NetFirewallRule -PolicyStore PersistentStore | Where-Object { $names.Values -ccontains $_.Name }
    foreach ($rule in $owned) {
        try {
            Remove-NetFirewallRule -PolicyStore PersistentStore -Name $rule.Name
        } catch {
            $failed += "$($rule.Name) $($_.Exception.Message)"
        }
    }
    $left = @(Get-NetFirewallRule -PolicyStore ActiveStore | Where-Object { $names.Values -ccontains $_.Name })
    if ($left.Count) { throw 'Active trial rules remain' }
    if ($failed.Count) { throw ($failed -join [Environment]::NewLine) }
}
if ($CleanupOnly) {
    Remove-PreviewRules
    return
}
if (!$Evidence) { throw 'Evidence path required' }

# Bound blocking firewall calls and pipe reads as well as the individual image waits.
function Invoke-PreviewPhase($Phase, $DeadlineMs) {
    $info = [Diagnostics.ProcessStartInfo]::new((Join-Path $PSHOME 'pwsh.exe'))
    $info.UseShellExecute = $false
    $info.WorkingDirectory = $PWD.Path
    foreach ($arg in '-NoProfile', '-NonInteractive', '-File', $PSCommandPath, '-Evidence', $Evidence, $Phase) {
        $info.ArgumentList.Add($arg)
    }
    $process = [Diagnostics.Process]::Start($info)
    try {
        $remaining = $DeadlineMs - $clock.ElapsedMilliseconds
        if ($remaining -le 0 -or !$process.WaitForExit([int]$remaining)) {
            $process.Kill($true)
            if (!$process.WaitForExit(5000)) { throw "$Phase termination not confirmed" }
            throw "Windows trial deadline exceeded during $Phase"
        }
        if ($process.ExitCode) { throw "$Phase failed with exit code $($process.ExitCode)" }
    } finally {
        $process.Dispose()
    }
}
if (!$TrialWorker) {
    # Reserve the final 30 seconds for cleanup if the worker cannot run its finally.
    try {
        Invoke-PreviewPhase '-TrialWorker' 150000
    } catch {
        Invoke-PreviewPhase '-CleanupOnly' 180000
        throw
    }
    return
}
$profiles = @(Get-NetFirewallProfile -PolicyStore ActiveStore)
if ($profiles.Count -ne 3 -or @($profiles | Where-Object Enabled -ne True).Count) {
    throw 'All firewall profiles must be enabled'
}
$supply = (Resolve-Path 'out/network/combined').Path
$root = (New-Item -ItemType Directory -Path (Join-Path $env:RUNNER_TEMP ("Preview offline " + [guid]::NewGuid()))).FullName
$outside = @('0.0.0.0-126.255.255.255', '128.0.0.0-255.255.255.255', '::2-ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff')
function Protect-PreviewImage($File, $Ranges, $Name) {
    $File = (Get-Item -LiteralPath $File).FullName
    $null = New-NetFirewallRule -Name $Name -DisplayName $Name -Program $File -Profile Any -Enabled True `
        -Direction Outbound -Action Block -RemoteAddress $Ranges
    $rule = Get-NetFirewallRule -PolicyStore ActiveStore -Name $Name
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
        # Drain both pipes concurrently. One extra byte detects overflow even without EOF.
        $timer = [Diagnostics.Stopwatch]::StartNew()
        $limit = 128KB
        $stdout = [byte[]]::new($limit + 1)
        $stderr = [byte[]]::new($limit + 1)
        $out = $child.StandardOutput.BaseStream.ReadAtLeastAsync($stdout, $stdout.Length, $false).AsTask()
        $err = $child.StandardError.BaseStream.ReadAtLeastAsync($stderr, $stderr.Length, $false).AsTask()
        $pending = [Collections.Generic.List[Threading.Tasks.Task]]::new()
        $pending.Add($out)
        $pending.Add($err)
        while ($pending.Count) {
            $remaining = [Math]::Max(0L, 15000 - $timer.ElapsedMilliseconds)
            $index = [Threading.Tasks.Task]::WaitAny($pending.ToArray(), [int]$remaining)
            if ($index -lt 0) { throw 'Trial deadline' }
            if ($pending[$index].Result -gt $limit) { throw 'Trial image output exceeded 128 KiB per stream' }
            $pending.RemoveAt($index)
        }
        $remaining = [Math]::Max(0L, 15000 - $timer.ElapsedMilliseconds)
        if (!$child.WaitForExit([int]$remaining)) { throw 'Trial deadline' }
        $utf8 = [Text.UTF8Encoding]::new($false, $true)
        $output = $utf8.GetString($stdout, 0, $out.Result)
        $diagnostic = $utf8.GetString($stderr, 0, $err.Result)
        if ($child.ExitCode) { throw "$File failed $diagnostic" }
        return $output.Replace("`r`n","`n") -replace "`n\z", ""
    } catch {
        if (!$child.HasExited) {
            $child.Kill($true)
            if (!$child.WaitForExit(5000)) { throw 'Child termination failed' }
        }
        throw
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
    foreach ($mode in $plans.Keys) {
        if ($mode -eq 'outbound-any') {
            $ranges = @('Any')
        } else {
            $ranges = $outside
        }
        $work = (New-Item -ItemType Directory -Path (Join-Path $root $mode)).FullName
        $cli = Join-Path $work 'qaplet-one.com'
        Copy-Item -LiteralPath "$supply/qaplet-one.com" -Destination $cli
        $trial = @{ cli_sha256 = Get-PreviewDigest $cli $true; rules = @{}; examples = @{} }
        $trial.rules.cli = Protect-PreviewImage $cli $ranges $names["$mode-cli"]
        $trial.version = Invoke-PreviewImage $cli @('--version')
        if ($trial.version -cne 'qaplet 0.3.0-alpha.1 (Embed SDK ABI 1)') { throw 'Wrong ABI' }
        foreach ($app in $plans[$mode]) {
            $result = New-PreviewPackage $app
            $image = Join-Path $work "$app.com"
            $trial.rules[$app] = Protect-PreviewImage $image $ranges $names["$mode-$app"]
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
    Remove-PreviewRules
}

[ordered]@{
    commit = $env:GITHUB_SHA
    run = $env:GITHUB_RUN_ID
    attempt = $env:GITHUB_RUN_ATTEMPT
    manifest = $env:NETWORK_SHA
    trials = $done
} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $Evidence -Encoding utf8NoBOM
