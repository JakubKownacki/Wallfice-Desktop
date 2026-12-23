# Wallfice 3.0.0 RC3. Test the unmodified portable archive on a disposable Windows workstation.
[CmdletBinding()]
param([string] $Archive, [switch] $RequireNativeX64)
$ErrorActionPreference = 'Stop'
$os = Get-CimInstance Win32_OperatingSystem
$build = [int]$os.BuildNumber
$cpu = (Get-CimInstance Win32_Processor | Select-Object -First 1).Architecture
$platform = switch ($cpu) { 9 {'x64'} 12 {'ARM64'} default {'other'} }
if ($os.ProductType -ne 1 -or $build -lt 10240 -or !$os.Version.StartsWith('10.0.')) { throw 'Expected a Windows 10/11 client OS.' }
if ($platform -eq 'other' -or ($RequireNativeX64 -and $platform -ne 'x64')) {throw 'Expected a native x64 host.'}
$expected = '33f188fdbc8c0b572cd70eb432c425064ce638aecccae67788cca58b24ea358c'
$filename = 'Wallfice-3.0.0-Praca-Windows-x64.zip'
$work = Join-Path ([IO.Path]::GetTempPath()) ('wfcheck-' + [guid]::NewGuid().ToString('N').Substring(0,8))
New-Item -ItemType Directory -Path $work | Out-Null
if (!$Archive) {
  $Archive = Join-Path $work $filename
  curl.exe --fail --location --silent --show-error --retry 2 --max-time 300 "https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.3/$filename" -o $Archive
  if ($LASTEXITCODE) {throw 'Download failed'}
}
if ((Get-FileHash -LiteralPath $Archive -Algorithm SHA256).Hash -ne $expected) { throw 'Unexpected portable SHA256' }
$path = Join-Path $work 'test'
Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::ExtractToDirectory((Resolve-Path -LiteralPath $Archive).Path, $path)
$root = Join-Path $path 'Wallfice'
$python = Join-Path $root 'runtime/python.exe'
$manifest = Join-Path $root 'components.json'
if ((Get-FileHash $manifest -Algorithm SHA256).Hash -ne '2b8e06e02f84abedfa9d653178c893e272d386d62ba63afc4146b1bba301b9f6') {throw 'Unexpected component manifest'}
$env:WALLFICE_HOME = Join-Path $work 'profile'
$env:PYTHONIOENCODING = 'utf-8'
$env:QT_QPA_PLATFORM = 'windows'
$report = [ordered]@{
  product = 'Wallfice RC3 portable x64'
  os = $os.Caption
  build = $build
  architecture = $platform
  nativeX64 = ($platform -eq 'x64')
  sha256 = $expected
  utc = (Get-Date).ToUniversalTime().ToString('o')
  results = [ordered]@{}
}
Write-Host "OS $($os.Caption) build $build host $platform / package x64"
function Test-Stage([string]$name, [scriptblock]$task) {
  try {
    Write-Host "Test $name"
    & $task
    $report.results[$name] = 'PASS'
  } catch {
    $report.results[$name] = 'FAIL'
    Write-Warning "$name failed: $($_.Exception.Message)"
  }
}
function Test-Python([string]$file, [string[]]$arguments) {
  & $python -I -B -X utf8 (Join-Path $PSScriptRoot $file) @arguments
  if ($LASTEXITCODE -ne 0) {throw "Test process exit $LASTEXITCODE"}
}
Test-Stage 'Components' {Test-Python 'scripts/windows/inspect_install.py' @($root,$manifest)}
Test-Stage 'Resources' {Test-Python 'scripts/review/resources.py' @($root)}
Test-Stage 'Editors' {Test-Python 'scripts/windows/test_release.py' @()}
foreach ($suite in @('test_candidate_integrity','test_wallfice12','test_final_candidate')) {
  Test-Stage $suite {Test-Python "tests/$suite.py" @('-v')}
}
Test-Stage 'Desktop window' {
  $appPath = Join-Path $root 'runtime/pythonw.exe'
  $launcher = Start-Process -FilePath (Join-Path $root 'Wallfice.exe') -WorkingDirectory $root -PassThru
  if (!$launcher.WaitForExit(30000) -or $launcher.ExitCode -ne 0) {throw 'Launcher failed'}
  foreach ($i in 1..70) {
    $app = Get-Process -Name 'pythonw' -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $appPath -and $_.MainWindowHandle -ne 0 -and $_.Responding -and $_.MainWindowTitle -eq 'Wallfice' } | Select-Object -First 1
    if ($app) {
      if (!$app.CloseMainWindow() -or !$app.WaitForExit(20000)) {throw 'Window did not close normally'}
      return
    }
    Start-Sleep -Seconds 1
  }
  throw 'No responsive Wallfice desktop window'
}
$json = $report | ConvertTo-Json -Depth 4
$json | Set-Content -Path (Join-Path $work 'results.json') -Encoding UTF8
Write-Host $json
Write-Host "Local report: $work\results.json"
if ($report.results.Values -contains 'FAIL') {throw 'One or more checks failed'}
