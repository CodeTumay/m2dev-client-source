$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
    $notes = Get-Content -LiteralPath 'integrations/mt2009/client-release-notes-mt2009.json' -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($notes.Count -ne 20) { throw 'Expected 20 release notes' }
    for ($i = 0; $i -lt $notes.Count; ++$i) {
        $note = $notes[$i]
        if ($note.version -ne ($notes[0].version - $i) -or -not $note.titleTr -or -not $note.titleEn -or -not $note.descriptionTr -or -not $note.descriptionEn) {
            throw 'Incomplete or out-of-order release note'
        }
    }
    cmd /c integrations\mt2009\build-launcher.cmd
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath 'integrations/mt2009/Launcher.exe' -PathType Leaf)) {
        throw 'Launcher build failed'
    }
    py -3 -m py_compile scripts/release-gate.py integrations/mt2009/market-webview/win32-link.py
    if ($LASTEXITCODE -ne 0) { throw 'Python source validation failed' }
} finally {
    Pop-Location
}
