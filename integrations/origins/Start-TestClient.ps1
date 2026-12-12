[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$GameDirectory,
    [string]$LauncherPath
)

$ErrorActionPreference = 'Stop'
$gameRoot = (Resolve-Path -LiteralPath $GameDirectory).Path
if (-not $LauncherPath) {
    $LauncherPath = Join-Path $gameRoot 'Launcher.exe'
}
$launcher = (Resolve-Path -LiteralPath $LauncherPath).Path
foreach ($relativePath in @('Metin2_Release.exe', 'pack/Index', 'pack/root.index', 'pack/root.data')) {
    if (-not (Test-Path -LiteralPath (Join-Path $gameRoot $relativePath) -PathType Leaf)) {
        throw "The Golden Age test folder is missing $relativePath."
    }
}

$compiler = Join-Path $env:WINDIR 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
if (-not (Test-Path -LiteralPath $compiler -PathType Leaf)) {
    throw 'Windows .NET Framework 4.x C# compiler was not found.'
}
$toolsRoot = Join-Path $gameRoot '.origins-test'
New-Item -ItemType Directory -Path $toolsRoot -Force | Out-Null
$helper = Join-Path $toolsRoot 'LiveTrial.exe'
& $compiler '/nologo' "/out:$helper" (Join-Path $PSScriptRoot 'LiveTrial.cs')
if ($LASTEXITCODE -ne 0) {
    throw "Test client helper compilation failed with code $LASTEXITCODE."
}
& $helper $gameRoot $launcher
if ($LASTEXITCODE -ne 0) {
    throw "Test client exited with code $LASTEXITCODE. See $gameRoot\live-trial.log if it exists."
}
