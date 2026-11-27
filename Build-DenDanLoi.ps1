[CmdletBinding()]
param(
    [string] $UnrealEditor,
    [switch] $Package,
    [switch] $OpenEditor
)

$ErrorActionPreference = 'Stop'
$project = Join-Path $PSScriptRoot 'DenDanLoi.uproject'
$script = Join-Path $PSScriptRoot 'Content\Python\build_den_dan_loi.py'
$statusPath = Join-Path $PSScriptRoot 'Saved\DenDanLoiBuild.json'
$map = '/Game/Exploration/Maps/LangDauNguon'

function Find-UnrealEditor {
    $roots = @()
    $manifest = Join-Path $env:ProgramData 'Epic\UnrealEngineLauncher\LauncherInstalled.dat'
    if (Test-Path -LiteralPath $manifest) {
        $installationList = (Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json).InstallationList
        $roots += $installationList | Where-Object AppName -Match '^UE_5\.(8|9|[1-9][0-9])($|\.)' |
            Sort-Object AppVersion -Descending | ForEach-Object InstallLocation
    }
    $epicManifests = Join-Path $env:ProgramData 'Epic\EpicGamesLauncher\Data\Manifests'
    if (Test-Path -LiteralPath $epicManifests) {
        $roots += Get-ChildItem -LiteralPath $epicManifests -Filter '*.item' | ForEach-Object {
            $item = Get-Content -LiteralPath $_.FullName -Raw | ConvertFrom-Json
            if ($item.AppName -like 'UE_5.*' -and !$item.bIsIncompleteInstall) {
                $item.InstallLocation
            }
        }
    }
    $builds = Get-Item -LiteralPath 'HKCU:\Software\Epic Games\Unreal Engine\Builds' -ErrorAction SilentlyContinue
    if ($builds) {
        $roots += $builds.GetValueNames() | ForEach-Object { $builds.GetValue($_) }
    }
    $knownLocations = @("${env:ProgramFiles}\Epic Games", 'D:\Epic Games', 'D:\Unreal', 'D:\UnrealEngine')
    foreach ($location in $knownLocations) {
        if (Test-Path -LiteralPath $location) {
            $roots += Get-ChildItem -LiteralPath $location -Directory -Filter 'UE_5.*' |
                Sort-Object Name -Descending | Select-Object -ExpandProperty FullName
        }
    }
    foreach ($root in ($roots | Where-Object { $_ } | Select-Object -Unique)) {
        $candidate = Join-Path $root 'Engine\Binaries\Win64\UnrealEditor.exe'
        $versionPath = Join-Path $root 'Engine\Build\Build.version'
        if ((Test-Path -LiteralPath $candidate -PathType Leaf) -and (Test-Path -LiteralPath $versionPath -PathType Leaf)) {
            $version = Get-Content -LiteralPath $versionPath -Raw | ConvertFrom-Json
            if ($version.MajorVersion -eq 5 -and $version.MinorVersion -ge 8) {
                return $candidate
            }
        }
    }
}

if (!$UnrealEditor) {
    $UnrealEditor = Find-UnrealEditor
}
if (!$UnrealEditor -or !(Test-Path -LiteralPath $UnrealEditor -PathType Leaf)) {
    throw 'Unreal Editor 5.8+ was not found. Install it with Epic Games Launcher or pass -UnrealEditor with the full path to UnrealEditor.exe.'
}
$UnrealEditor = (Resolve-Path -LiteralPath $UnrealEditor).Path
$editorFolder = Split-Path -Parent $UnrealEditor
$engine = (Get-Item -LiteralPath $editorFolder).Parent.Parent.FullName
$editorCmd = Join-Path $editorFolder 'UnrealEditor-Cmd.exe'
if (!(Test-Path -LiteralPath $editorCmd -PathType Leaf)) {
    throw "UnrealEditor-Cmd.exe is missing in $editorFolder"
}

if (Test-Path -LiteralPath $statusPath) {
    Remove-Item -LiteralPath $statusPath
}
Write-Host 'Generating Unreal assets. See Saved\Logs\DenDanLoi.log for Unreal output.'
& $editorCmd $project '/Engine/Maps/Entry' "-ExecutePythonScript=$script" -unattended -NoSplash -nullrhi -stdout -UTF8Output
$editorResult = $LASTEXITCODE
$report = if (Test-Path -LiteralPath $statusPath) { Get-Content -LiteralPath $statusPath -Raw | ConvertFrom-Json }
if ($editorResult -ne 0 -or !$report -or $report.phase -ne 'ready' -or !(Test-Path -LiteralPath $report.map)) {
    $detail = if ($report.error) { $report.error } else { 'See Saved\Logs\DenDanLoi.log.' }
    throw "Unreal asset generation did not finish (exit $editorResult). $detail"
}
Write-Host "Map ready at $($report.map)"

if ($Package) {
    $runUat = Join-Path $engine 'Build\BatchFiles\RunUAT.bat'
    $archive = Join-Path $PSScriptRoot 'Builds\Windows'
    & $runUat BuildCookRun "-project=$project" -noP4 -unattended -utf8output -nocompileeditor -platform=Win64 `
        -clientconfig=Development -skipbuild -cook "-map=$map" -stage -pak -archive "-archivedirectory=$archive"
    if ($LASTEXITCODE -ne 0) {
        throw "Windows packaging failed with exit code $LASTEXITCODE"
    }
    $game = Join-Path $archive 'DenDanLoi.exe'
    if (!(Test-Path -LiteralPath $game -PathType Leaf)) {
        throw "Packaging reported success. The expected program is missing at $game"
    }
    Write-Host "Windows build ready at $game"
}

if ($OpenEditor) {
    Start-Process -FilePath $UnrealEditor -ArgumentList @(('"' + $project + '"'), $map)
}
