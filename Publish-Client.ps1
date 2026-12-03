[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Runtime,
    [string]$Repository = 'CodeTumay/m2dev-client-source',
    [string]$Commit,
    [switch]$RequireCurrentMain
)

$ErrorActionPreference = 'Stop'
$Runtime = (Resolve-Path -LiteralPath $Runtime).Path
if (!$Commit) { $Commit = git -C $PSScriptRoot rev-parse HEAD }
if ($Commit -cnotmatch '^[a-f0-9]{40}$') { throw 'A full Git commit is required.' }
$tag = 'client-' + $Commit
$release = & gh release list --repo $Repository --limit 50 --json tagName,isDraft,isLatest | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'GitHub release lookup failed.' }
if ($release | Where-Object { $_.tagName -eq $tag -and !$_.isDraft }) {
    Write-Host "$tag is already published."
    exit 0
}

$working = Join-Path ([IO.Path]::GetTempPath()) ('m2dev-release-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory $working | Out-Null
$upload = [System.Collections.Generic.List[string]]::new()
$previous = @{}
$latest = $release | Where-Object isLatest | Select-Object -First 1
if ($latest) {
    $last = Join-Path $working 'previous.json'
    & gh release download $latest.tagName --repo $Repository --pattern client-update.json --output $last
    if ($LASTEXITCODE -ne 0) { throw 'The current client release manifest could not be read.' }
    foreach ($file in (Get-Content -LiteralPath $last -Raw | ConvertFrom-Json).files) { $previous[$file.path] = $file }
}

function Get-SourceFingerprint([string[]]$Paths) {
    $objects = & git -C $PSScriptRoot rev-parse @($Paths | ForEach-Object { "${Commit}:$_" })
    if ($LASTEXITCODE -ne 0) { throw 'Could not identify client sources.' }
    return ($objects -join '/')
}
$assetsBase = [regex]::Match((Get-Content -LiteralPath (Join-Path $PSScriptRoot 'Build-Client.ps1') -Raw), '\$assetCommit\s*=\s*''([a-f0-9]{40})''').Groups[1].Value
if (!$assetsBase) { throw 'Could not identify the base game assets.' }
$nativeInputs = Get-SourceFingerprint @('src','vendor','extern','buildtool','CMakeLists.txt')
$packingInputs = Get-SourceFingerprint @('src/PackMaker','src/PackLib','vendor','CMakeLists.txt')
$paths = [ordered]@{
    'Launcher.exe' = Get-SourceFingerprint @('launcher','src/UserInterface/metin2.ico')
    'Metin2_Release.exe' = $nativeInputs
    'D3DCompiler_43.dll' = ''
    'D3DX9_43.dll' = ''
}
$overlayPacks = @(Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot 'client-overlay/assets') -Directory | Select-Object -ExpandProperty Name)
$filteredPacks = @(Get-Content -LiteralPath (Join-Path $PSScriptRoot 'client-overlay/filtered-packs.txt'))
$filterSource = Get-SourceFingerprint @('Build-Client.ps1','client-overlay/filtered-packs.txt')
foreach ($name in ($overlayPacks + $filteredPacks | Sort-Object -Unique)) {
    if ($name -notmatch '^[a-zA-Z0-9_-]{1,80}$') { throw "Invalid game pack name: $name" }
    $tree = if ($name -in $overlayPacks) { Get-SourceFingerprint @("client-overlay/assets/$name") } else { '' }
    if ($name -in $filteredPacks -or $name -in @('root','uiscript')) { $tree += "/$filterSource" }
    $paths["pack/$name.pck"] = "$assetsBase/$packingInputs/$tree"
}
if (!$paths.Contains('pack/root.pck')) { throw 'The game script pack is missing.' }

$records = foreach ($path in $paths.Keys) {
    $source = $paths[$path]
    $last = $previous[$path]
    $data = Join-Path $Runtime $path
    if ($source -and $last -and $last.source -eq $source) { $last; continue }
    $info = Get-Item -LiteralPath $data
    if ($info.Length -le 0 -or $info.Length -gt 200MB) { throw "Unsupported file size: $path" }
    $hash = (Get-FileHash -LiteralPath $data -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($last -and $last.sha256 -eq $hash) { $last; continue }
    $name = $path.Replace('/','-') + '-' + $hash.Substring(0,16)
    $destination = Join-Path $working $name
    Copy-Item -LiteralPath $data -Destination $destination
    $upload.Add($destination)
    [ordered]@{ path = $path; asset = $name; tag = $tag; sha256 = $hash; size = $info.Length; source = $source }
}

$manifest = Join-Path $working 'client-update.json'
$json = [ordered]@{ schema = 1; version = $tag; files = @($records) } | ConvertTo-Json -Depth 6
[IO.File]::WriteAllText($manifest, $json, [Text.UTF8Encoding]::new($false))
$upload.Add($manifest)
$bootstrap = Join-Path $working 'Launcher.exe'
Copy-Item -LiteralPath (Join-Path $Runtime 'Launcher.exe') -Destination $bootstrap
$upload.Add($bootstrap)

if ($RequireCurrentMain) {
    $tip = & gh api "repos/$Repository/git/ref/heads/main" --jq .object.sha
    if ($LASTEXITCODE -ne 0) { throw 'Could not verify the current main branch.' }
    if ($tip -ne $Commit) { Write-Host 'Newer main revision queued; skipping this build.'; exit 0 }
}
if (!($release | Where-Object tagName -eq $tag)) {
    & gh release create $tag --repo $Repository --target $Commit --title "Aervyron $($Commit.Substring(0,8))" --draft `
        --notes 'Mevcut istemci klasörü için otomatik güncelleme. Eski başlatıcı kullanıyorsanız ekli Launcher.exe dosyasını oyun klasörüne bir defa kopyalayın.'
    if ($LASTEXITCODE -ne 0) { throw 'Could not create GitHub release draft.' }
}
& gh release upload $tag @upload --repo $Repository --clobber
if ($LASTEXITCODE -ne 0) { throw 'Could not publish all client files.' }
if ($RequireCurrentMain) {
    $tip = & gh api "repos/$Repository/git/ref/heads/main" --jq .object.sha
    if ($LASTEXITCODE -ne 0) { throw 'Could not verify the current main branch.' }
    if ($tip -ne $Commit) { Write-Host 'A newer revision will publish; keeping this upload as a draft.'; exit 0 }
}
& gh release edit $tag --repo $Repository --draft=false --latest
if ($LASTEXITCODE -ne 0) { throw 'Could not activate the client release.' }
Write-Host "Client release $tag published."
