param([Parameter(Mandatory)][string]$BuildRoot, [Parameter(Mandatory)][string]$Commit)

$ErrorActionPreference = 'Stop'
$runtime = Join-Path $BuildRoot 'game'
$report = Join-Path $env:RUNNER_TEMP 'windows-build.json'
$asset = git -C $runtime rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $asset -ne 'ecef2dcdb89f5d0344677b2902ad175809b70f52') { throw 'Unexpected base assets' }
$compiler = Get-ChildItem (Join-Path $BuildRoot 'native/CMakeFiles') -Recurse -Filter 'CMakeCXXCompiler.cmake' |
    Select-String -Pattern '^set\(CMAKE_CXX_COMPILER_VERSION "([^"]+)"\)$' |
    Select-Object -First 1
if (!$compiler) { throw 'Windows compiler version missing' }
$version = $compiler.Matches[0].Groups[1].Value
$dx = (Get-FileHash -LiteralPath (Join-Path $env:RUNNER_TEMP 'directx.nupkg')).Hash.ToLowerInvariant()
py -3 scripts/check-windows-build.py $runtime
if ($LASTEXITCODE -ne 0) { throw 'Windows build health failed' }
$arguments = @(
    'record', '--root', $runtime, '--report', $report, '--commit', $Commit, '--kind', 'windows-client',
    '--input', "base-assets=$asset", '--input', "directx-sha256=$dx", '--input', "msvc=$version",
    '--input', "cmake=$((cmake --version)[0])", '--input', "runner=$env:ImageVersion",
    '--file', 'Launcher.exe', '--file', 'Metin2_Release.exe', '--file', 'assets/PackMaker.exe',
    '--file', 'D3DCompiler_43.dll', '--file', 'D3DX9_43.dll', '--tree', 'pack'
)
py -3 scripts/build-evidence.py @arguments
if ($LASTEXITCODE -ne 0) { throw 'Could not record Windows build' }
py -3 scripts/build-evidence.py verify --root $runtime --report $report --commit $Commit
if ($LASTEXITCODE -ne 0) { throw 'Windows artifact verification failed' }
