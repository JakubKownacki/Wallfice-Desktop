# Disposable CI host only. Check the actual installer, GUI, and uninstall.
param(
    [Parameter(Mandatory)][string]$Installer,
    [Parameter(Mandatory)][string]$Manifest,
    [string]$PreviewFolder,
    [string]$SignedSource
)
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') {
    throw 'Wyłącznie na jednorazowym komputerze testowym GitHub Actions.'
}
$root = Join-Path $env:LOCALAPPDATA 'Programs/Wallfice/3.0.0'
$registry = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Wallfice-3.0.0'
if ((Test-Path $root) -or (Test-Path $registry)) { throw 'Wymagany czysty profil' }
$file = (Resolve-Path $Installer).Path
if ((Get-Item $file).VersionInfo.ProductVersion -ne '3.0.0.11') { throw 'Zła wersja instalatora' }
$env:WALLFICE_HOME = Join-Path $env:RUNNER_TEMP 'Próby użytkownika Łódź'
$env:PYTHONIOENCODING = 'utf-8'
$python = Join-Path $root 'runtime/python.exe'
$pythonw = Join-Path $root 'runtime/pythonw.exe'
$exe = Join-Path $root 'Wallfice.exe'
$remove = Join-Path $root 'Odinstaluj.exe'
function Confirm-WallficeWindow {
$ready = $false
for ($i=0; $i -lt 60; $i++) {
    Start-Sleep -Seconds 1
    $app = Get-Process -Name pythonw -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $pythonw -and $_.MainWindowHandle -ne 0 } | Select-Object -First 1
    if ($app -and $app.Responding -and $app.MainWindowTitle -eq 'Wallfice') {
        Write-Host "Otwarto okno $($app.MainWindowTitle)"
        $ready = $true
        $null = $app.CloseMainWindow()
        if (-not $app.WaitForExit(15000)) { throw 'Program nie zamknął się po teście' }
        break
    }
}
if (-not $ready) { throw 'Brak potwierdzenia otwarcia okna Wallfice' }
}
$interactive = $file -like '*-Windows-x64.exe'
if ($interactive) {
    # Exercise the actual default choices without manually supplying the model.
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Text;
public static class SetupButton {
    [DllImport("user32.dll")] public static extern IntPtr GetDlgItem(IntPtr h, int id);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h,StringBuilder s,int n);
    [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h,uint m,IntPtr w,IntPtr l);
}
'@
    $install = Start-Process -FilePath $file -PassThru
    $clicked = $false
    for ($i=0; $i -lt 120; $i++) {
        Start-Sleep -Milliseconds 250
        $install.Refresh()
        if ($install.HasExited) { break }
        $button = [SetupButton]::GetDlgItem($install.MainWindowHandle,1)
        if ($button -eq [IntPtr]::Zero) { continue }
        $label = [Text.StringBuilder]::new(120)
        $null = [SetupButton]::GetWindowText($button,$label,120)
        if ($label.ToString().Replace('&','') -eq 'Instaluj') {
            $clicked = [SetupButton]::PostMessage($button,0xF5,[IntPtr]::Zero,[IntPtr]::Zero)
            break
        }
    }
    if (!$clicked) { throw 'Brak przycisku Instaluj' }
    Write-Host 'OK single Install click'
    if (!$install.WaitForExit(1200000)) { throw 'Installation did not complete' }
} else {
    $install = Start-Process -FilePath $file -ArgumentList '/S' -Wait -PassThru
}
if ($install.ExitCode -ne 0) { throw "Kod błędu instalacji $($install.ExitCode)" }
if (!(Test-Path $registry) -or !(Test-Path $remove)) { throw 'Brak wpisu deinstalatora' }
if ((Get-Item $exe).VersionInfo.ProductVersion -ne '3.0.0.11') { throw 'Zła wersja aplikacji' }
if ($SignedSource) {
    foreach ($name in @('Wallfice.exe','Odinstaluj.exe')) {
        $expectedHash = (Get-FileHash -LiteralPath (Join-Path $SignedSource $name) -Algorithm SHA256).Hash
        if ((Get-FileHash -LiteralPath (Join-Path $root $name) -Algorithm SHA256).Hash -ne $expectedHash) {
            throw "Zainstalowany plik różni się od podpisanego pliku $name"
        }
    }
}
& $python -I -B -X utf8 (Join-Path $PSScriptRoot 'inspect_install.py') $root (Resolve-Path $Manifest).Path
if ($LASTEXITCODE -ne 0) { throw 'Niezgodność zainstalowanych składników' }
Write-Host 'OK Zainstalowano Wallfice 3.0.0'
if ($interactive) {
    Confirm-WallficeWindow
    Write-Host 'OK automatic launch after setup'
}
if ($interactive -or $file -like '*Full-Offline-x64.exe' -or $file -like '*Wallfice-Instaluj.exe') {
    $probeArgs = @()
    if ($file -like '*Full-Offline-x64.exe') { $probeArgs += '--book' }
    & $python -I -B -X utf8 (Join-Path $PSScriptRoot 'model_probe.py') @probeArgs
    if ($LASTEXITCODE -ne 0) { throw 'Local GGUF integration failed' }
}
& $python -I -B -X utf8 (Join-Path $PSScriptRoot "offline_help.py") $root
if ($LASTEXITCODE -ne 0) { throw "Niepełna instrukcja po instalacji" }
& $python -I -B -X utf8 (Join-Path $PSScriptRoot "check_documents.py")
if ($LASTEXITCODE -ne 0) { throw "Pisma po instalacji" }
$marker = Join-Path $env:WALLFICE_HOME 'test-user-data.txt'
New-Item -ItemType Directory -Force $env:WALLFICE_HOME | Out-Null
Set-Content -Path $marker -Value 'test'
if ((Test-Path (Join-Path $root 'Sprawdz-Wallfice.cmd')) -or (Test-Path (Join-Path $root 'scripts/windows/test_release.py'))) { throw 'Pakiet użytkownika zawiera testy' }
& $python -I -B -X utf8 (Join-Path $PSScriptRoot 'test_release.py')
if ($LASTEXITCODE -ne 0) { throw 'Nieudany test programu na Windows' }
& $python -I -B -X utf8 (Join-Path $PSScriptRoot '../review/resources.py') $root
if ($LASTEXITCODE -ne 0) { throw 'Błędny zasób po instalacji' }
# Candidate layout assertions depend on the Windows font backend, like PDF rendering.
# The separate Ubuntu regression job still covers Qt offscreen.
$env:QT_QPA_PLATFORM = 'windows'
try {
    foreach ($case in @('test_mail_retention.py','test_review_exports.py','test_recording_release.py','test_easy_start.py')) {
        & $python -I -B -X utf8 (Join-Path $PSScriptRoot "../../tests/$case") -v
        if ($LASTEXITCODE -ne 0) {throw "Niepowodzenie testu $case"}
    }
    & $python -I -B -X utf8 (Join-Path $PSScriptRoot '../../tests/test_candidate_integrity.py') -v
    if ($LASTEXITCODE -ne 0) { throw 'Nieudane testy kandydata po instalacji' }
    & $python -I -B -X utf8 (Join-Path $PSScriptRoot '../../tests/test_wallfice12.py') -v
    if ($LASTEXITCODE -ne 0) { throw 'Testy regresji nie powiodły się' }
    & $python -I -B -X utf8 (Join-Path $PSScriptRoot '../../tests/test_final_candidate.py') -v
    if ($LASTEXITCODE -ne 0) { throw 'Testy Ratunku i Fali nie powiodły się' }
    & $python -I -B -X utf8 (Join-Path $PSScriptRoot "../../tests/test_studio_release.py") -v
    if ($LASTEXITCODE -ne 0) { throw "Studio regression failed" }
    if ($PreviewFolder) {
        & $python -I -B -X utf8 (Join-Path $PSScriptRoot 'preview.py') $PreviewFolder
        if ($LASTEXITCODE -ne 0) { throw 'Nie udało się przygotować podglądu' }
    }
} finally {
    Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue
}
$start = Start-Process -FilePath $exe -PassThru
if (-not $start.WaitForExit(20000) -or $start.ExitCode -ne 0) { throw 'Błąd programu startowego' }
Confirm-WallficeWindow
if (($file -like '*-Offline-x64.exe' -or $file -like '*Wallfice-Instaluj.exe') -and $file -notlike '*Full-Offline*') {
    $reinstall = Start-Process -FilePath $file -ArgumentList '/S' -Wait -PassThru
    if ($reinstall.ExitCode -ne 0 -or (Get-Content $marker) -ne 'test') { throw 'Reinstallation failed' }
    & $python -I -B -X utf8 (Join-Path $PSScriptRoot 'inspect_install.py') $root (Resolve-Path $Manifest).Path
    if ($LASTEXITCODE -ne 0) { throw 'Reinstallation mismatch' }
    Write-Host 'OK same-version reinstall with profile'
}
$uninstall = Start-Process -FilePath $remove -ArgumentList '/S' -Wait -PassThru
if ($uninstall.ExitCode -ne 0) { throw 'Błąd odinstalowania' }
for ($i=0; $i -lt 30 -and (Test-Path $remove); $i++) { Start-Sleep -Seconds 1 }
if ((Test-Path $exe) -or (Test-Path $remove) -or (Test-Path $registry) -or (Test-Path $python)) { throw 'Niepełna deinstalacja' }
if (!(Test-Path $marker) -or (Get-Content $marker) -ne 'test') { throw 'Zmiana danych użytkownika' }
Write-Host 'OK Odinstalowano program i zachowano profil testowy'
