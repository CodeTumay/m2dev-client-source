# Exercise the real report with synthetic Windows events and no access to user logs.
$ErrorActionPreference='Stop'
$empty=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
function Get-WinEvent {
    [CmdletBinding()]
    param([hashtable]$FilterHashtable,[int]$MaxEvents)
    if($FilterHashtable.LogName -ne 'Microsoft-Windows-CodeIntegrity/Operational' -or
       $FilterHashtable.Id -ne 3077 -or $FilterHashtable.StartTime -isnot [datetime] -or
       $MaxEvents -ne 500){ throw 'Bad filter' }
    if($scenario -eq 'empty'){throw 'NoMatchingEventsFound'}
    if($scenario -eq 'denied'){throw 'Access denied'}
    foreach($pair in @(
        'FileName|Metin2_Release.exe|explorer.exe',
        'File Name|component.dll|Metin2_Release.exe',
        'FileName|unrelated.dll|other.exe'
    )){
        $field,$leaf,$proc=$pair.Split('|')
        $xml="<Event><EventData><Data Name='$field'>C:\Private\$leaf</Data><Data Name='ProcessName'>C:\Private\$proc</Data></EventData></Event>"
        $record=[pscustomobject]@{TimeCreated=[datetime]'2026-12-12T01:02:03';Payload=$xml}
        $record|Add-Member ScriptMethod ToXml { $this.Payload }
        $record
    }
}
try{
    foreach($scenario in 'blocked','empty','denied'){
        $report=(& "$PSScriptRoot\Origins-Diagnostics.ps1" -GameFolder $empty.FullName) -join "|"
        if($scenario -eq 'blocked' -and ($report -notmatch 'Metin2_Release.exe' -or
            $report -notmatch 'component.dll' -or $report -match 'Private|unrelated' -or
            $report -notmatch 'sayisi: 2')){throw 'Incorrect event filtering or path disclosure'}
        if($scenario -eq 'empty' -and $report -notmatch 'No event 3077'){throw 'Empty log misreported'}
        if($scenario -eq 'denied' -and $report -notmatch 'log unavailable'){throw 'Denied log misreported'}
    }
    Write-Output 'Diagnostics passed: blocked, unrelated, privacy, empty and denied'
}finally{[IO.Directory]::Delete($empty.FullName)}
