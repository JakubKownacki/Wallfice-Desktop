param([Parameter(Mandatory=$true)][string]$Instalator)
$ErrorActionPreference = 'Stop'
$root = (Get-Item -LiteralPath $PSScriptRoot).Parent.Parent.FullName
$previous = Join-Path $root 'Wallfice-Setup.exe'
$installer = (Resolve-Path -LiteralPath $Instalator).Path
if (!(Test-Path -LiteralPath $previous)) { throw 'Brak referencyjnego instalatora wydawcy.' }
$current = Get-AuthenticodeSignature -LiteralPath $previous
$next = Get-AuthenticodeSignature -LiteralPath $installer
if ($current.Status -ne 'Valid' -or $next.Status -ne 'Valid' -or $next.SignerCertificate.Thumbprint -ne $current.SignerCertificate.Thumbprint) { throw 'Nie potwierdzono zgodnosci podpisow wydawcy.' }
$old = [version](Get-Item -LiteralPath $previous).VersionInfo.FileVersion
$new = [version](Get-Item -LiteralPath $installer).VersionInfo.FileVersion
if ($new -le $old) { throw 'Wskaz nowsza wersje.' }
Start-Process -FilePath $installer -Wait
