[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Launcher,
    [Parameter(Mandatory)][string]$Game,
    [Parameter(Mandatory)][ValidatePattern('^[0-9A-Fa-f]{40}$')][string]$PublisherThumbprint
)
$ErrorActionPreference = 'Stop'
foreach ($file in @($Launcher,$Game)) {
    $signature = Get-AuthenticodeSignature -LiteralPath $file
    if ($signature.Status -ne 'Valid' -or $null -eq $signature.SignerCertificate -or
        $signature.SignerCertificate.Thumbprint -ne $PublisherThumbprint -or
        $null -eq $signature.TimeStamperCertificate) {
        throw "Trusted, timestamped publisher signature required for $([IO.Path]::GetFileName($file)) ($($signature.Status))."
    }
    Write-Output "Verified $([IO.Path]::GetFileName($file))"
}
