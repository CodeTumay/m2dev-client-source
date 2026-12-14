# Read-only. No upload, settings changes, administrator prompt or account data.
[CmdletBinding()]
param([string]$GameFolder=$PSScriptRoot)
$ErrorActionPreference='Stop'
$folder=(Resolve-Path -LiteralPath $GameFolder).Path
$names=@('Metin2-Origins-Golden-Age-Launcher.exe','Launcher.exe','Metin2_Release.exe','D3DCompiler_43.dll','D3DX9_43.dll','granny2.dll')
$manifest=Join-Path $folder 'client-update-origins.json'
$entries=@()
if(Test-Path -LiteralPath $manifest -PathType Leaf){
    try { $entries=@((Get-Content -LiteralPath $manifest -Raw -Encoding UTF8|ConvertFrom-Json).files) }
    catch { Write-Output 'Manifest unreadable / Guncelleme listesi okunamadi' }
}
foreach($name in $names){
    $file=Join-Path $folder $name
    if(!(Test-Path -LiteralPath $file -PathType Leaf)){continue}
    $key=if($name -eq $names[0]){'Launcher.exe'}else{$name}
    $known=@($entries|Where-Object {$_.path -eq $key})
    try{
        $status=(Get-AuthenticodeSignature -LiteralPath $file).Status
        $hash=(Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash
        $match=if($known.Count -eq 1){$known[0].sha256 -eq $hash}else{'N/A'}
        Write-Output "$name | Authenticode=$status | SHA256=$hash | LocalManifestMatch=$match"
    }catch{ Write-Output "$name | unreadable" }
}
$found=0
try{
    $filter=@{LogName='Microsoft-Windows-CodeIntegrity/Operational';Id=3077;StartTime=(Get-Date).AddDays(-7)}
    $events=Get-WinEvent -FilterHashtable $filter -MaxEvents 500 -ErrorAction Stop
    foreach($event in $events){
        $data=([xml]$event.ToXml()).Event.EventData.Data
        $file=($data|Where-Object {$_.Name -in 'FileName','File Name'}).'#text'
        $process=($data|Where-Object {$_.Name -in 'ProcessName','Process Name'}).'#text'
        if(!$file){continue}
        $leaf=[IO.Path]::GetFileName($file)
        if(($leaf -notin $names -and $process -notmatch '\\(Metin2_Release|Metin2-Origins-Golden-Age-Launcher|Launcher)\.exe$' -and $file -notmatch '\\\.origins-patch\\') -or $leaf -notmatch '^[\w .-]+\.(exe|dll)$'){continue}
        $found++
        Write-Output ("3077 | {0:s} | {1}" -f $event.TimeCreated,$leaf)
    }
    Write-Output "Matching Windows blocks / Eslesen engel sayisi: $found"
}catch{
    if($_.FullyQualifiedErrorId -like 'NoMatchingEventsFound*'){Write-Output 'No event 3077 / 3077 kaydi bulunamadi'}
    else{Write-Output 'Windows event log unavailable / Windows olay kaydi okunamadi'}
}
