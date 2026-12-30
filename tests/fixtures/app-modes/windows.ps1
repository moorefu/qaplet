# SPDX-License-Identifier: MIT
# Run with Windows PowerShell in a fresh process. All files stay under -Output.
param([Parameter(Mandatory)][string]$Kit,[Parameter(Mandatory)][string]$Output)
$ErrorActionPreference='Stop'
$inputDir=(Resolve-Path -LiteralPath $Kit).Path
$out=(New-Item -ItemType Directory -Path $Output).FullName
$tool=Join-Path $inputDir 'qaplet-one.com'
$record=Get-Content "$inputDir/build.json" -Raw -Encoding UTF8|ConvertFrom-Json
if((Get-FileHash -LiteralPath $tool).Hash -ne $record.tool){throw 'Tool digest mismatch'}
$src=(New-Item -ItemType Directory -Path "$out/fixture").FullName
[IO.File]::WriteAllText("$src/main.mjs","throw new Error('sensitive marker');",[Text.UTF8Encoding]::new($false))
& $tool pack $src -o "$out/fail.qjb"
if($LASTEXITCODE){throw 'pack'}
function Stop-FixtureChild([Diagnostics.Process]$Child, [string]$Directory) {
    if($Child.HasExited){return}
    $cleanup=[ordered]@{pid=$Child.Id;killRequested=$true;confirmed=$false;waitMs=5000}
    try {
        $Child.Kill()
        $cleanup.confirmed=$Child.WaitForExit($cleanup.waitMs)
        if(!$cleanup.confirmed){throw 'Child exit not confirmed after Kill'}
        $cleanup.exit=$Child.ExitCode
    } finally {
        $cleanup|ConvertTo-Json|Set-Content "$Directory/forced-cleanup.json" -Encoding UTF8
    }
}

$report=@()
foreach($mode in 'cli','gui'){
    $image="$out/$mode.exe"
    & $tool compile "$out/fail.qjb" --mode $mode -o $image
    if($LASTEXITCODE){throw 'compile'}
    foreach($scenario in 'throw','no-browser','check'){
        $dir=(New-Item -ItemType Directory -Path "$out/$mode-$scenario").FullName
        $file=if($scenario -eq 'throw'){$image}elseif($mode -eq 'gui'){"$inputDir/Orbit/Orbit.exe"}else{"$inputDir/Orbit/Orbit-cli.com"}
        if($scenario -ne 'throw'){
            $sha=if($mode -eq 'gui'){$record.apps.Orbit.sha256}else{$record.apps.Orbit.cli}
            if((Get-FileHash $file).Hash -ne $sha){throw 'Application digest mismatch'}
        }
        $arguments=if($scenario -eq 'check'){'--check'}elseif($scenario -eq 'throw'){''}else{"--browser=C:\qaplet-missing-9bca\missing.exe"}
        $start=[Diagnostics.ProcessStartInfo]::new($file,$arguments)
        $start.WorkingDirectory=$dir
        $start.UseShellExecute=$false
        $start.RedirectStandardError=$start.RedirectStandardInput=$start.RedirectStandardOutput=$true
        $p=[Diagnostics.Process]::Start($start)
        try {
            $stdout=$p.StandardOutput.ReadToEndAsync()
            $stderr=$p.StandardError.ReadToEndAsync()
            $p.StandardInput.Close()
            $dialog=$false
            if($mode -eq 'gui' -and $scenario -ne 'check'){
                # Interactive contract. Read only the child started here.
                for($n=0;$n -lt 45 -and !$p.HasExited;$n++){
                    $p.Refresh()
                    if($p.MainWindowHandle -ne [IntPtr]::Zero -and
                       $p.MainWindowTitle -ceq 'Qaplet application error'){$dialog=$true;break}
                    Start-Sleep -Milliseconds 100
                }
            }
            if(!$p.WaitForExit(12000)){throw 'Timed out'}
            if($mode -eq 'gui' -and $scenario -ne 'check' -and !$dialog){throw 'No visible GUI diagnostic'}
            $a=$stdout.Result
            $b=$stderr.Result
            $logs=@(Get-ChildItem -LiteralPath $dir -File -Filter '*.log')
            $row=[ordered]@{mode=$mode;scenario=$scenario;visibleDiagnostic=$dialog;exit=$p.ExitCode;stdoutLength=$a.Length;stderrLength=$b.Length;logs=@($logs | ForEach-Object {$_.Name})}
            $report+=@($row)
            $report|ConvertTo-Json -Depth 4|Set-Content "$out/report.json" -Encoding UTF8
            if($p.ExitCode -ne [int]($scenario -ne 'check')){throw 'Unexpected exit status'}
            if($mode -eq 'gui' -and ($a -or $b)){throw 'GUI wrote to inherited output'}
            if($scenario -eq 'check'){
                if($logs.Count -or ($mode -eq 'cli' -and $a -notmatch 'Orbit')){throw 'Check output mismatch'}
            }elseif($scenario -eq 'no-browser'){
                if($logs.Count -ne 1 -or (Get-Content -LiteralPath $logs[0].FullName -Raw) -notmatch 'Could not open'){throw 'Application log'}
                if($mode -eq 'cli' -and $b -notmatch 'Could not open'){throw 'CLI stderr missing'}
            }elseif($mode -eq 'gui'){
                if($logs.Count -ne 1 -or $logs[0].Name -notmatch '^qaplet-gui-\d+\.log$'){throw 'Host log'}
                $text=Get-Content -LiteralPath $logs[0].FullName -Raw
                if($text -notmatch 'Verify the original QJB' -or $text -match 'sensitive marker'){throw 'Unexpected GUI diagnostic'}
            }elseif($logs.Count -or $b -notmatch 'sensitive marker'){throw 'Missing CLI exception detail'}
        } finally {
            try {Stop-FixtureChild $p $dir}
            finally {$p.Dispose()}
        }
    }
}

# Isolated shortcut fault injection. Simulate a conflicting Tide link created
# between validation and publication. Leave the competing file in place.
if('QapletShortcut' -as [type]){throw 'Run this contract in a fresh PowerShell process'}
Add-Type -TypeDefinition @"
using System;
using System.IO;
public static class QapletShortcut {
    public static string Conflict;
    public static string Initialize(string path,string name) {
        if(name=="Tide")File.WriteAllText(Conflict,"keep");
        return "org.qaplet.sample."+name;
    }
}
"@
$local=(New-Item -ItemType Directory -Path "$out/shortcuts").FullName
Copy-Item -LiteralPath "$inputDir/build.json" -Destination $local
foreach($name in 'Orbit','Tide'){
    [void](New-Item -ItemType Directory -Path "$local/$name")
    Copy-Item -LiteralPath "$inputDir/$name/$name.exe" -Destination "$local/$name"
}
[QapletShortcut]::Conflict="$local/Tide/Tide.lnk"
foreach($case in 'late-conflict','preflight'){
    $caught=$false
    try { & "$inputDir/shortcuts.ps1" -Kit $local } catch {
        if($case -eq 'preflight' -and $_.Exception.Message -notlike 'Use a fresh*'){throw}
        $caught=$true
    }
    if(!$caught -or (Test-Path "$local/Orbit/Orbit.lnk") -or
       [IO.File]::ReadAllText([QapletShortcut]::Conflict) -ne 'keep' -or
       @(Get-ChildItem -LiteralPath $local -Force -Directory -Filter '.lnk-*').Count){throw 'Unsafe shortcut rollback'}
}
'PASS 6 launch contracts, 2 shortcut refusal contracts'
