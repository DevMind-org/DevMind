param([Parameter(Mandatory=$true)][string]$Plan)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Speech
$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $speaker.SelectVoice("Microsoft Zira Desktop")
    $speaker.Rate = 0
    $folder = Split-Path (Resolve-Path -LiteralPath $Plan)
    $lines = Get-Content -LiteralPath $Plan -Encoding UTF8 -Raw | ConvertFrom-Json
    foreach ($item in $lines) {
        $speaker.SetOutputToWaveFile((Join-Path $folder ($item.key + ".wav")))
        $speaker.Speak($item.voice)
        $speaker.SetOutputToNull()
    }
} finally {
    $speaker.Dispose()
}
