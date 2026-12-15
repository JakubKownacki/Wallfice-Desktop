# Prepare the same five inputs as tools/offline.py, then remove the downloaded
# single file from the isolated runner folder. Keep the model out of artifacts.
param([Parameter(Mandatory)][string]$Model)
$ErrorActionPreference = 'Stop'
$Expected = @(
    'b9bda2d0093a23da3551c952bd05db3b70888d3745ff7bcae740c3fb56f900f5'
    'eeab5d67088330c936e7a2e4b18beb1f0a2ed84cef9b5e5d60c577c99a9ed55a'
    '2a0bcc552c80bb2cded7e6eb95266c876f61b31f31d34e54d656ca652868b8ca'
    '6904905f4b87f5399f12005ed1a81139f2df14c5d7ed30dc55dad4a15401e7e6'
    '905249511b0dee91f8d5357e2a55448fd47a430fd70982451f57275d44d061c3'
)
$Source = Get-Item -LiteralPath $Model
if ($env:GITHUB_ACTIONS -ne 'true' -or $Source.Name -ne 'Qwen3-4B-Instruct-2507-Q4_K_M.gguf' -or $Source.Length -ne 2497281120) {
    throw 'Expected temporary runner model'
}
$InputFile = $Source.OpenRead()
try {
    $Buffer = [byte[]]::new(4MB)
    for ($i = 1; $i -le $Expected.Count; $i++) {
        $Part = Join-Path $Source.DirectoryName ('Wallfice-Qwen.{0:000}' -f $i)
        $OutputFile = [IO.File]::Open($Part, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
        try {
            $Remaining = [int][Math]::Min([long]500000000, ($InputFile.Length - $InputFile.Position))
            while ($Remaining -gt 0) {
                $N = $InputFile.Read($Buffer, 0, [Math]::Min($Remaining, $Buffer.Length))
                if ($N -le 0) { throw 'Short model read' }
                $OutputFile.Write($Buffer, 0, $N)
                $Remaining -= $N
            }
        } finally { $OutputFile.Dispose() }
        if ((Get-FileHash -LiteralPath $Part -Algorithm SHA256).Hash -ne $Expected[$i - 1]) {
            throw "USB part $i checksum failed"
        }
    }
} finally { $InputFile.Dispose() }
Remove-Item -LiteralPath $Source.FullName
Write-Host 'OK five checked USB parts, no complete GGUF beside setup'
