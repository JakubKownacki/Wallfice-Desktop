# Disposable Windows runner only. Verify each executable before starting it.
param(
    [Parameter(Mandatory)][ValidateSet('USB','Portable')][string]$Variant,
    [Parameter(Mandatory)][string]$PublisherSubject
)
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') {
    throw 'Wymagany jednorazowy komputer GitHub Actions.'
}
$verify = Join-Path $PSScriptRoot 'verify_signed.ps1'
$reference = (Resolve-Path 'candidate/Wallfice-3.0.0-Windows-x64.exe').Path
$checks = @{ PublisherSubject = $PublisherSubject; ReferenceInstaller = $reference }
$work = Join-Path $env:RUNNER_TEMP ('Kontrola ąę ' + [guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $work | Out-Null
if ($Variant -eq 'USB') {
    $wizard = (Resolve-Path 'candidate/Wallfice-3.0.0-USB.exe').Path
    $carrier = (Resolve-Path 'candidate/Wallfice-Instaluj.exe').Path
    $list = (Resolve-Path 'candidate/usb-3.0.0.json').Path
    & $verify -Installer $wizard @checks -CheckOnly
    & $verify -Installer $carrier @checks -CheckOnly
    # The new installer cannot be fetched from a public tag before publication.
    Copy-Item -LiteralPath $carrier -Destination $work
    $process = Start-Process -FilePath $wizard -ArgumentList "/S /D=$work" -PassThru -Wait
    if ($process.ExitCode) { throw 'Błąd kreatora USB' }
    $rows = Get-Content -Raw -LiteralPath $list | ConvertFrom-Json
    $actual = @(Get-ChildItem -LiteralPath $work -File -Force)
    if ($rows.Count -ne 10 -or $actual.Count -ne 10) { throw 'Brak plików USB' }
    foreach ($item in $actual) {
        $row = @($rows | Where-Object { $_.name -ceq $item.Name })
        if ($row.Count -ne 1 -or $item.Length -ne $row[0].size -or
            (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash -ne $row[0].sha256) {
            throw "Niezgodny plik USB $($item.Name)"
        }
    }
    $setup = Join-Path $work 'Wallfice-Instaluj.exe'
    & $verify -Installer $setup @checks -ManifestPath 'candidate/components.json'
    $tested = @($wizard, $carrier, $list)
} else {
    $archive = (Resolve-Path 'candidate/Wallfice-3.0.0-Windows-x64.zip').Path
    7z x -y "-o$work" $archive -bso0
    if ($LASTEXITCODE) { throw 'Błąd rozpakowania' }
    $root = Join-Path $work 'Wallfice'
    & $verify -Installer "$root/Wallfice.exe" @checks -CheckOnly
    $env:WALLFICE_HOME = Join-Path $env:RUNNER_TEMP 'Próby ZIP'
    $py = Join-Path $root 'runtime/python.exe'
    & $py -I -B -X utf8 "$PSScriptRoot/offline_help.py" $root
    if ($LASTEXITCODE) { throw 'Brak pomocy' }
    & $py -I -B -X utf8 "$PSScriptRoot/inspect_install.py" $root 'candidate/components.json'
    if ($LASTEXITCODE) { throw 'Niezgodny zestaw składników' }
    foreach ($case in @('check_documents.py', 'test_release.py')) {
        & $py -I -B -X utf8 "$PSScriptRoot/$case"
        if ($LASTEXITCODE) { throw "Niepowodzenie testu $case" }
    }
    $tested = @($archive)
}
$tested | ForEach-Object {
    (Get-FileHash -LiteralPath $_ -Algorithm SHA256).Hash.ToLowerInvariant()
} | Set-Content -Encoding ascii digest.txt
