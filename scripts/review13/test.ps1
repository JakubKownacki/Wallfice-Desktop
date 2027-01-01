param([switch]$SplitSpeech)
$ErrorActionPreference = 'Stop'
if (-not $env:RUNNER_TEMP) { $env:RUNNER_TEMP = [IO.Path]::GetTempPath() }
$env:WALLFICE_HOME = Join-Path $env:RUNNER_TEMP ('wallfice-test-' + [guid]::NewGuid().ToString('N'))
$root = Join-Path $env:LOCALAPPDATA 'Programs/Wallfice/3.0.0'
$managed = Join-Path $env:LOCALAPPDATA 'Wallfice'
if ((Test-Path $root) -or (Test-Path $managed)) { throw 'Test requires a clean user and a fresh installation' }
if ($SplitSpeech) {
    $exe = (Resolve-Path check/Wallfice-1.3.4-Test-Instaluj.exe).Path
    $volume = (Resolve-Path check/Wallfice-1.3.4-Test-Mowa.zip).Path
    if ((Get-FileHash $volume -Algorithm SHA256).Hash -ne '4087dc5c2dcbab4d2f9774ac5731a52ac8cb64daad20b667f06e35eb52731114') { throw 'Incorrect speech volume' }
} else {
    $exe = (Resolve-Path check/Wallfice-1.3.4-Windows-x64.exe).Path
}
Get-FileHash $exe -Algorithm SHA256 | Format-List
function Install-WallficeTest {
    $p = Start-Process $exe -ArgumentList '/S' -Wait -PassThru
    if ($p.ExitCode -ne 0) { throw "Setup failed $($p.ExitCode)" }
    if ((Get-FileHash (Join-Path $root 'speech/ggml-small-q5_1.bin')).Hash -ne 'ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb') { throw 'Incorrect recognition model' }
    foreach ($path in @($exe, "$root\Wallfice.exe")) {
        $v = (Get-Item $path).VersionInfo
        if ($v.ProductVersion -ne '1.3.4.0') { throw "Incorrect version $($v.ProductVersion)" }
    }
}
Install-WallficeTest
$python = Join-Path $root 'runtime/python.exe'
foreach ($file in @('scripts/windows/test_release.py','scripts/windows/check_reset.py','scripts/windows/check_atelier.py','scripts/windows/check_links.py','scripts/windows/check_creative.py','scripts/windows/check_daily.py','scripts/windows/check_gosia.py','scripts/windows/check_photo.py')) {
    & $python -I -B -X utf8 -u $file
    if ($LASTEXITCODE -ne 0) { throw "Check failed: $file" }
}
$p = Start-Process (Join-Path $root 'Wallfice.exe') -PassThru
if (!$p.WaitForExit(30000) -or $p.ExitCode -ne 0) { throw 'Launcher failed' }
for ($i=0; $i -lt 60; $i++) {
    Start-Sleep 1
    $window = Get-Process -Name pythonw -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq "$root\runtime\pythonw.exe" -and $_.MainWindowHandle -ne 0 -and $_.Responding } | Select-Object -First 1
    if ($window -and $window.MainWindowTitle -like 'Wallfice*') { break }
}
if (!$window -or $window.MainWindowTitle -notlike 'Wallfice*') { throw 'No responsive window' }
Write-Host $window.MainWindowTitle
$null = $window.CloseMainWindow()
if (!$window.WaitForExit(20000)) { throw 'Could not close Wallfice' }
$db = Join-Path $env:WALLFICE_HOME "workspace.sqlite"
$before = (Get-FileHash $db).Hash
Install-WallficeTest
if ((Get-FileHash $db).Hash -ne $before) { throw 'Upgrade changed user data' }
# A disposable standard profile, a restored profile, film projects and
# a cache. The separate custom workspace must survive the uninstall.
if (Test-Path $managed) { throw 'Unexpected standard profile, refusing cleanup' }
foreach ($scope in @($managed,(Join-Path $managed ('profiles/' + ('a' * 32))))) {
    foreach ($sub in @('sources','film-projects/1','models/piper','wallfice-cache/jobs','wyniki')) {
        $path = Join-Path $scope $sub
        New-Item -ItemType Directory -Force $path | Out-Null
        Set-Content -LiteralPath (Join-Path $path 'fixture.txt') -Value 'temporary fixture'
    }
    Copy-Item -LiteralPath $db -Destination (Join-Path $scope 'workspace.sqlite')
}
Set-Content -LiteralPath (Join-Path $managed 'active-profile.txt') -Value ('a' * 32)
$p = Start-Process (Join-Path $root 'Odinstaluj.exe') -ArgumentList '/S' -PassThru -Wait
if ($p.ExitCode -ne 0 -or (Test-Path "$root\Wallfice.exe")) { throw 'Uninstall failed' }
if ((Get-FileHash $db).Hash -ne $before) { throw 'Uninstall changed an external workspace' }
if (Test-Path $managed) { throw 'App-owned data left after uninstall' }
if (Test-Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Wallfice-3.0.0') { throw 'Uninstall registration still present' }
if (Test-Path (Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Wallfice\Wallfice.lnk')) { throw 'Shortcut still present' }
Write-Host 'Standard and restored profiles, local models, film projects and work files removed. External files untouched.'
Write-Host 'Windows x64 OK: installer, local profile, launch, upgrade and removal'
