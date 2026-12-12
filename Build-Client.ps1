[CmdletBinding()]
param(
    [string]$BuildDirectory = (Join-Path $PSScriptRoot '.build'),
    [string]$CMake = 'cmake',
    [string]$VisualStudioInstance,
    [string]$AssetRepository = 'https://github.com/d1str4ught/m2dev-client.git',
    [string]$DirectXPackage,
    [switch]$UpdateOnly,
    [switch]$BinariesOnly,
    [switch]$ReproducibleExecutables,
    [ValidateRange(1,16)][int]$Jobs = 4
)

$ErrorActionPreference = 'Stop'
$assetCommit = 'ecef2dcdb89f5d0344677b2902ad175809b70f52'
$buildRoot = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($BuildDirectory)
$native = Join-Path $buildRoot 'native'
$runtime = Join-Path $buildRoot 'game'
$directX = Join-Path $buildRoot 'directx'

function Invoke-Checked {
    param([string]$Program,[string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program exited with code $LASTEXITCODE." }
}

function Build-Launcher {
    $compiler = Join-Path $env:WINDIR 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    $references = @('System.Web.Extensions.dll', 'System.Windows.Forms.dll', 'System.Drawing.dll', 'System.Net.Http.dll')
    $options = @('/nologo', '/target:winexe', '/codepage:65001')
    if ($ReproducibleExecutables) {
        $installation = $VisualStudioInstance
        if (!$installation) {
            $vswhere = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio/Installer/vswhere.exe'
            $installation = & $vswhere -latest -products '*' -version '[17.0,18.0)' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
            if ($LASTEXITCODE -ne 0 -or !$installation) { throw 'Visual Studio 2022 C++ tools were not found.' }
        }
        $compiler = Join-Path $installation 'MSBuild/Current/Bin/Roslyn/csc.exe'
        $framework = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Reference Assemblies/Microsoft/Framework/.NETFramework/v4.8'
        $references = @('mscorlib.dll', 'System.dll', 'System.Core.dll') + $references |
            ForEach-Object { Join-Path $framework $_ }
        $options += @('/noconfig', '/nostdlib+', '/deterministic+', '/langversion:5', ("/pathmap:$PSScriptRoot=/_/source"))
    }
    $options += @($references | ForEach-Object { "/reference:$_" })
    $options += @(
        ('/win32icon:' + (Join-Path $PSScriptRoot 'src/UserInterface/metin2.ico')),
        ('/resource:' + (Join-Path $PSScriptRoot 'integrations/origins/origins-wordmark.png') + ',Origins.Wordmark'),
        ('/out:' + (Join-Path $runtime 'Launcher.exe')),
        (Join-Path $PSScriptRoot 'launcher/Launcher.cs'),
        (Join-Path $PSScriptRoot 'launcher/ClientUpdater.cs')
    )
    Invoke-Checked $compiler $options
}

New-Item -ItemType Directory -Force $buildRoot | Out-Null
$configure = @('-S', $PSScriptRoot, '-B', $native, '-G', 'Visual Studio 17 2022', '-A', 'x64')
if ($VisualStudioInstance) { $configure += '-DCMAKE_GENERATOR_INSTANCE=' + $VisualStudioInstance }
if ($ReproducibleExecutables) { $configure += '-DORIGINS_REPRODUCIBLE_EXES=ON' }
Invoke-Checked $CMake $configure
Invoke-Checked $CMake @('--build',$native,'--config','Release','--target','UserInterface','PackMaker','--parallel',"$Jobs")

if ($BinariesOnly) {
    New-Item -ItemType Directory -Force $runtime | Out-Null
    $release = Join-Path $native 'bin/Release'
    Copy-Item -LiteralPath (Join-Path $release 'Metin2_Release.exe'), (Join-Path $release 'PackMaker.exe') -Destination $runtime -Force
    Build-Launcher
    return
}

if (!(Test-Path -LiteralPath (Join-Path $runtime '.git'))) {
    Invoke-Checked 'git' @('init',$runtime)
    Invoke-Checked 'git' @('-C',$runtime,'remote','add','origin',$AssetRepository)
}
$checkedOut = (Get-Content -LiteralPath (Join-Path $runtime '.git/HEAD') -Raw).Trim()
if ($checkedOut -ne $assetCommit) {
    Invoke-Checked 'git' @('-C',$runtime,'fetch','--depth','1','origin',$assetCommit)
    Invoke-Checked 'git' @('-C',$runtime,'checkout','--detach',$assetCommit)
}

$overlay = Join-Path $PSScriptRoot 'client-overlay'
Copy-Item -Path (Join-Path $overlay 'assets/*') -Destination (Join-Path $runtime 'assets') -Recurse -Force
foreach ($language in 'tr','en') {
    $logoPath = "locale/locale/$language/ui/logo.tga"
    $target = Join-Path $runtime "assets/$logoPath"
    New-Item -ItemType Directory -Force (Split-Path -Parent $target) | Out-Null
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot "integrations/origins/runtime/$logoPath") -Destination $target -Force
}
$alchemyScripts = @(
    'assets/root/uidragonsoul.py',
    'assets/root/dragon_soul_refine_settings.py',
    'assets/uiscript/uiscript/expandedtaskbar.py',
    'assets/uiscript/uiscript/beltinventorywindow.py',
    'assets/locale/locale/common/map/metin2_map_spiderdungeon_03_point.txt',
    'assets/uiscript/uiscript/dragonsoulwindow.py',
    'assets/uiscript/uiscript/dragonsoulrefinewindow.py'
)
foreach ($script in $alchemyScripts) {
    $file = Join-Path $runtime $script
    if (Test-Path -LiteralPath $file -PathType Leaf) {
        Remove-Item -LiteralPath $file
    }
}
$filteredPacks = @(Get-Content -LiteralPath (Join-Path $overlay 'filtered-packs.txt'))
foreach ($pack in $filteredPacks) {
    $packRoot = Join-Path $runtime "assets/$pack"
    $alchemyImages = Join-Path $packRoot 'ymir work/ui/dragonsoul'
    if (Test-Path -LiteralPath $alchemyImages -PathType Container) {
        Get-ChildItem -LiteralPath $alchemyImages -File | ForEach-Object { Remove-Item -LiteralPath $_.FullName }
    }
    $itemIcons = Join-Path $packRoot 'icon/item'
    if (Test-Path -LiteralPath $itemIcons -PathType Container) {
        Get-ChildItem -LiteralPath $itemIcons -File | Where-Object {
            $_.BaseName -match '^(27998|30270|50252|5025[5-9]|50260|515(0[1-9]|[1-9][0-9])|516([0-3][0-9]|4[0-6])|10000[0-2]|100[1-5]00|1[1-6][0-4][0-4][0-9]{2}|180[0-8][0-9]|18900|30327|76019)$'
        } | ForEach-Object { Remove-Item -LiteralPath $_.FullName }
    }
}
$retiredMap = Join-Path $runtime 'assets/metin2_patch_sd/metin2_map_spiderdungeon_03'
if (Test-Path -LiteralPath $retiredMap -PathType Container) {
    $resolvedMap = (Resolve-Path -LiteralPath $retiredMap).Path
    $assetRoot = (Resolve-Path -LiteralPath (Join-Path $runtime 'assets/metin2_patch_sd')).Path
    if ($resolvedMap -ne (Join-Path $assetRoot 'metin2_map_spiderdungeon_03')) { throw 'Unexpected Spider Dungeon map path.' }
    Get-ChildItem -LiteralPath $resolvedMap -Recurse -File | ForEach-Object { Remove-Item -LiteralPath $_.FullName }
}
$runtimeConfig = Join-Path $runtime 'config'
New-Item -ItemType Directory -Force $runtimeConfig | Out-Null
foreach ($name in @('metin2.cfg','locale.cfg')) {
    if (!(Test-Path -LiteralPath (Join-Path $runtimeConfig '.m2dev-configured'))) {
        Copy-Item -LiteralPath (Join-Path $overlay ('config/' + $name)) -Destination (Join-Path $runtimeConfig $name) -Force
    }
}
New-Item -ItemType File -Force (Join-Path $runtimeConfig '.m2dev-configured') | Out-Null
$release = Join-Path $native 'bin/Release'
Copy-Item -LiteralPath (Join-Path $release 'Metin2_Release.exe') -Destination $runtime -Force
Copy-Item -LiteralPath (Join-Path $release 'PackMaker.exe') -Destination (Join-Path $runtime 'assets/PackMaker.exe') -Force

if (!(Test-Path -LiteralPath (Join-Path $directX 'build/native/release/bin/x64/D3DX9_43.dll'))) {
    $archive = Join-Path $buildRoot 'Microsoft.DXSDK.D3DX.9.29.952.8.zip'
    if ($DirectXPackage) {
        Copy-Item -LiteralPath $DirectXPackage -Destination $archive -Force
    } elseif (!(Test-Path -LiteralPath $archive)) {
        Invoke-WebRequest -UseBasicParsing -Uri 'https://api.nuget.org/v3-flatcontainer/microsoft.dxsdk.d3dx/9.29.952.8/microsoft.dxsdk.d3dx.9.29.952.8.nupkg' -OutFile $archive
    }
    Expand-Archive -LiteralPath $archive -DestinationPath $directX -Force
}
foreach ($name in @('D3DCompiler_43.dll','D3DX9_43.dll')) {
    $file = Join-Path $directX ('build/native/release/bin/x64/' + $name)
    $signature = Get-AuthenticodeSignature -FilePath $file
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
        throw "Microsoft signature verification failed for $name."
    }
    Copy-Item -LiteralPath $file -Destination $runtime -Force
}
$notices = Join-Path $runtime 'licenses/DirectX'
New-Item -ItemType Directory -Force $notices | Out-Null
Copy-Item -LiteralPath (Join-Path $directX 'LICENSE.txt'),(Join-Path $directX 'NOTICE.md') -Destination $notices -Force

Build-Launcher

$packDirectory = Join-Path $runtime 'pack'
New-Item -ItemType Directory -Force $packDirectory | Out-Null
$assets = Join-Path $runtime 'assets'
$packer = Join-Path $assets 'PackMaker.exe'
$pending = [System.Collections.Generic.Queue[object]]::new()
$overridePacks = @(Get-ChildItem -LiteralPath (Join-Path $overlay 'assets') -Directory | Select-Object -ExpandProperty Name)
$overridePacks += $filteredPacks
function Wait-Pack {
    $entry = $pending.Dequeue()
    $entry.Process.WaitForExit()
    if ($entry.Process.ExitCode -ne 0) { throw "PackMaker failed for $($entry.Name)." }
    $entry.Process.Dispose()
}
try {
    foreach ($directory in Get-ChildItem -LiteralPath $assets -Directory | Where-Object {
        $_.Name -ne 'zz_ignore_old' -and (!$UpdateOnly -or $_.Name -in $overridePacks)
    }) {
        $arguments = @('--input',('"' + $directory.Name + '"'),'--output',('"' + $packDirectory + '"'))
        $process = Start-Process -FilePath $packer -ArgumentList $arguments -WorkingDirectory $assets -WindowStyle Hidden -PassThru
        $pending.Enqueue(@{Name=$directory.Name;Process=$process})
        if ($pending.Count -ge $Jobs) { Wait-Pack }
    }
    while ($pending.Count -gt 0) { Wait-Pack }
} finally {
    while ($pending.Count -gt 0) {
        $process = $pending.Dequeue().Process
        if (!$process.HasExited) { $process.Kill(); $process.WaitForExit() }
        $process.Dispose()
    }
}

if ($UpdateOnly) { Write-Host "Client update assets are ready in $runtime." }
else { Write-Host "Build complete. Start $(Join-Path $runtime 'Launcher.exe') and sign in with your game account." }
