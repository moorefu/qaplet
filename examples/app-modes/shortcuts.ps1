# SPDX-License-Identifier: MIT
# For a fresh, trusted, private unpack directory. No system registration.
param([Parameter(Mandatory)][string]$Kit)
$ErrorActionPreference='Stop'
$folder=(Resolve-Path -LiteralPath $Kit).Path
$info=Get-Content -Raw -LiteralPath (Join-Path $folder 'build.json') -Encoding utf8|ConvertFrom-Json
$plan=foreach($name in 'Orbit','Tide'){
    $dir=Join-Path $folder $name
    $image=Join-Path $dir ($name+'.exe')
    $path=Join-Path $dir ($name+'.lnk')
    $record=$info.apps.$name
    if((Get-FileHash -LiteralPath $image).Hash -ne $record.sha256){throw 'Application digest mismatch'}
    $version=[Diagnostics.FileVersionInfo]::GetVersionInfo($image)
    if($record.name -cne $name -or $record.app_id -cne "org.qaplet.sample.$name" -or
       $version.ProductName -cne $name -or $version.FileVersion -cne $record.version){
        throw 'Application identity mismatch'
    }
    if(Test-Path -LiteralPath $path){throw 'Use a fresh directory for the demo shortcuts'}
    [pscustomobject]@{name=$name;dir=$dir;image=$image;path=$path;src=$null;appId=$null;sha=$null;published=$false}
}
if(!('QapletShortcut' -as [type])){Add-Type -Path "$PSScriptRoot/WindowsIdentity.cs"}
$temp=Join-Path $folder ('.lnk-'+[Guid]::NewGuid().ToString('N'))
[void](New-Item -ItemType Directory -Path $temp)
$complete=$false
$shell=$null
try {
    $shell=New-Object -ComObject WScript.Shell
    foreach($item in $plan){
        $item.src=Join-Path $temp ($item.name+'.lnk')
        $link=$shell.CreateShortcut($item.src)
        try {
            $link.TargetPath=$item.image
            $link.IconLocation=$item.image+',0'
            $link.WorkingDirectory=$item.dir
            $link.Description=$item.name+' desktop timer'
            $link.Save()
        } finally {[void][Runtime.InteropServices.Marshal]::ReleaseComObject($link)}
        $item.appId=[QapletShortcut]::Initialize($item.src,$item.name)
        if($item.appId -cne "org.qaplet.sample.$($item.name)"){throw 'Shortcut ID readback mismatch'}
        # The Shell may normalize fields. Check the saved link before publishing either one.
        $saved=$shell.CreateShortcut($item.src)
        try {
            $icon=$saved.IconLocation
            $comma=$icon.LastIndexOf(',')
            if($saved.TargetPath -ne $item.image -or $saved.WorkingDirectory -ne $item.dir -or
               $saved.Arguments -or $comma -lt 1 -or $icon.Substring(0,$comma) -ne $item.image -or
               $icon.Substring($comma+1).Trim() -ne '0'){
                throw 'Shortcut target or icon readback mismatch'
            }
        } finally {[void][Runtime.InteropServices.Marshal]::ReleaseComObject($saved)}
        $item.sha=(Get-FileHash -LiteralPath $item.src).Hash
    }
    foreach($item in $plan){
        # Fail without overwriting a destination that appeared after preflight.
        [IO.File]::Move($item.src,$item.path)
        $item.published=$true
    }
    $complete=$true
} finally {
    foreach($item in $plan){
        if(!$complete -and $item.published -and [IO.File]::Exists($item.path)){
            if((Get-FileHash -LiteralPath $item.path).Hash -eq $item.sha){
                [IO.File]::Delete($item.path)
            } else {Write-Warning "Keeping changed shortcut $($item.name)"}
        }
        if($item.src -and [IO.File]::Exists($item.src)){[IO.File]::Delete($item.src)}
    }
    [IO.Directory]::Delete($temp)
    if($shell){[void][Runtime.InteropServices.Marshal]::ReleaseComObject($shell)}
}
foreach($item in $plan){
    [pscustomobject]@{name=$item.name;link=$item.path;appId=$item.appId}
}
