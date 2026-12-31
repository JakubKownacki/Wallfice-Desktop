$ErrorActionPreference = 'Stop'
$env:WALLFICE_HOME = Join-Path $env:RUNNER_TEMP 'test-user'
$root = Join-Path $env:LOCALAPPDATA 'Programs/Wallfice/3.0.0'
if (Test-Path $root) { throw 'Expected clean install' }
$exe = (Resolve-Path check/Wallfice-1.3.3-Windows-x64.exe).Path
Get-FileHash $exe -Algorithm SHA256 | Format-List
function Install-WallficeTest {
    $p = Start-Process $exe -ArgumentList '/S' -Wait -PassThru
    if ($p.ExitCode -ne 0) { throw "Setup failed $($p.ExitCode)" }
    foreach ($path in @($exe, "$root\Wallfice.exe")) {
        $v = (Get-Item $path).VersionInfo
        if ($v.ProductVersion -ne '1.3.3.0') { throw "Incorrect version $($v.ProductVersion)" }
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
$p = Start-Process (Join-Path $root 'Odinstaluj.exe') -ArgumentList '/S' -PassThru -Wait
if ($p.ExitCode -ne 0 -or (Test-Path "$root\Wallfice.exe")) { throw 'Uninstall failed' }
if ((Get-FileHash $db).Hash -ne $before) { throw 'Silent uninstall changed user data' }
Write-Host 'Windows x64 OK: installer, local profile, launch, upgrade and removal'
