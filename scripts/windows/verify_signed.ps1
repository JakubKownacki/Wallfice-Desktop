# Validate a private candidate on a disposable Windows runner. Install only after verifying all signed parts.
param(
    [Parameter(Mandatory)][string]$Installer,
    [Parameter(Mandatory)][string]$PublisherSubject,
    [Parameter(Mandatory)][string]$ReferenceInstaller,
    [string]$ManifestPath,
    [switch]$CheckOnly
)
$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($PublisherSubject)) { throw 'Brak wystawcy zatwierdzonego dla projektu.' }
function Confirm-WallficeSignature([string]$Path) {
    $signature = Get-AuthenticodeSignature -LiteralPath $Path
    if ($signature.Status -ne 'Valid' -or $signature.SignatureType -ne 'Authenticode') {
        throw "Brak zaufanego podpisu Authenticode dla $Path ($($signature.Status))."
    }
    if ($signature.SignerCertificate.Subject -cne $PublisherSubject) { throw "Inny wydawca pliku $Path" }
    if (!$signature.TimeStamperCertificate) { throw "Brak znacznika czasu dla $Path" }
    $version = (Get-Item -LiteralPath $Path).VersionInfo
    if ($version.FileVersion -ne '3.0.0.11' -or $version.ProductVersion -ne '3.0.0.11' -or $version.ProductName -ne 'Wallfice') {
        throw "Niezgodny produkt lub wersja w $Path"
    }
    if ($script:expectedSigner -and $signature.SignerCertificate.Thumbprint -cne $script:expectedSigner) {
        throw "Niezgodny certyfikat w $Path"
    }
    $script:expectedSigner = $signature.SignerCertificate.Thumbprint
    Write-Host "Poprawny podpis $Path"
}
$script:expectedSigner = $null
Confirm-WallficeSignature $ReferenceInstaller
Confirm-WallficeSignature $Installer
if ($CheckOnly) { return }
$dir = Join-Path ([System.IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $dir | Out-Null
try {
    & 7z x $Installer "-o$dir" -y -bso0
    if ($LASTEXITCODE -ne 0) { throw 'Błąd odczytu instalatora' }
    foreach ($name in @('Wallfice.exe','Odinstaluj.exe')) {
        $items = @(Get-ChildItem -LiteralPath $dir -Filter $name -File -Recurse)
        if ($items.Count -ne 1) { throw "Nieprawidłowa liczba plików $name" }
        Confirm-WallficeSignature $items[0].FullName
        if ($name -eq 'Wallfice.exe') { $root = $items[0].Directory.FullName }
    }
    $manifest = if ($ManifestPath) { $ManifestPath } else { Join-Path (Split-Path (Resolve-Path $Installer).Path) 'components.json' }
    & (Join-Path $PSScriptRoot 'test_setup.ps1') -Installer $Installer -Manifest $manifest -SignedSource $root
} finally {
    Remove-Item -LiteralPath $dir -Recurse -Force
}
