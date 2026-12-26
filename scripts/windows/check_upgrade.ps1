$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') {
    throw 'Only run on a disposable GitHub runner'
}
$expected = @{
    '4' = 'aeafd92aef2a610b2a90ea8c329c8bcf770e911d7f9e2667f38361baaf6b6467'
    '7' = 'e3f562dedef1e7e29fb9605c04640ba6138eb7b7e47c9b483ebf67af436c0891'
}
if (!$expected.ContainsKey($env:OLD)) { throw 'Unsupported upgrade' }
$root = Join-Path $env:LOCALAPPDATA 'Programs/Wallfice/3.0.0'
$env:WALLFICE_HOME = Join-Path $env:RUNNER_TEMP 'Próby aktualizacji Łódź'
if ((Test-Path $root) -or (Test-Path $env:WALLFICE_HOME)) { throw 'Need a clean profile' }
$legacy = Join-Path $env:RUNNER_TEMP 'previous.exe'
$setup = (Resolve-Path 'candidate/Wallfice-3.0.0-Windows-x64.exe').Path
$entry = @(Get-Content 'candidate/SHA256SUMS.txt' | Where-Object { $_ -match '^[a-f0-9]{64}  Wallfice-3\.0\.0-Windows-x64\.exe$' })
if ($entry.Count -ne 1 -or (Get-FileHash $setup).Hash -ne $entry[0].Substring(0,64)) { throw 'Candidate digest' }
curl.exe --fail --silent --show-error --location --retry 3 "https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.$env:OLD/Wallfice-3.0.0-Windows-x64.exe" -o $legacy
if ($LASTEXITCODE -or (Get-FileHash $legacy).Hash -ne $expected[$env:OLD]) { throw 'Legacy installer digest' }
function Install-WallficeTrial([string]$File, [string]$Step) {
    $result = Start-Process -FilePath $File -ArgumentList '/S' -Wait -PassThru
    if ($result.ExitCode) { throw "Setup failed $Step, code $($result.ExitCode)" }
    $version = (Get-Item "$root/Wallfice.exe").VersionInfo.ProductVersion
    Write-Host "Wallfice $Step $version"
    if (($Step -eq 'verify') -ne ($version -eq '3.0.0.10')) { throw 'Unexpected launcher version' }
    & "$root/runtime/python.exe" -I -B -X utf8 (Join-Path $PSScriptRoot 'upgrade_profile.py') $Step
    if ($LASTEXITCODE) { throw "Profile failed $Step" }
}
Install-WallficeTrial $legacy create
$original = (Get-FileHash "$root/Wallfice.exe").Hash
Install-WallficeTrial $setup verify
$result = Start-Process -FilePath "$root/Odinstaluj.exe" -ArgumentList '/S' -Wait -PassThru
if ($result.ExitCode -or (Test-Path "$root/Wallfice.exe")) { throw 'Uninstall failed' }
Install-WallficeTrial $legacy restore
if ((Get-FileHash "$root/Wallfice.exe").Hash -ne $original) { throw 'Original launcher not restored' }
Write-Host "OK RC$env:OLD upgrade and separate restore"
