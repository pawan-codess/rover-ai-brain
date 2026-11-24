param(
    [switch]$Inspect,
    [switch]$Setup,
    [switch]$Online,
    [switch]$Local,
    [switch]$InstallVoice,
    [switch]$SampleVoice,
    [switch]$VerboseAudio,
    [switch]$WakeBeep,
    [ValidateSet('en_US-ryan-medium', 'en_US-ryan-low', 'en_GB-alan-low', 'en_US-ljspeech-medium')]
    [string]$Voice = 'en_US-ryan-medium',
    [ValidateRange(0.01, 1.0)]
    [double]$WakeThreshold = 0.5,
    [ValidateRange(0, 30)]
    [double]$FollowupSeconds = 8,
    [ValidateRange(320, 1600)]
    [int]$EndpointMs = 800,
    [ValidateRange(100, 3000)]
    [int]$VadThreshold = 500,
    [ValidateRange(80, 480)]
    [int]$MinSpeechMs = 80,
    [ValidateRange(0.08, 10)]
    [double]$SpeechStartSeconds = 3,
    [ValidateSet('tiny.en', 'base.en')]
    [string]$WhisperModel = 'tiny.en',
    [ValidateRange(1, 16)]
    [int]$Threads = 2,
    [string]$InputDevice,
    [string]$OutputDevice
)

$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Run install.py with your Python 3.11 executable to create .venv first.'
}

function Invoke-RoverPython {
    & $python @args
    if ($LASTEXITCODE -ne 0) {
        throw "ROVER Python exited with code $LASTEXITCODE."
    }
}

Push-Location $PSScriptRoot
try {
    if ($Inspect) {
        git status --short --branch
        git log -1 --oneline
        Get-CimInstance Win32_OperatingSystem | Select-Object Caption, OSArchitecture
        Get-CimInstance Win32_Processor | Select-Object Name, NumberOfCores, NumberOfLogicalProcessors
        Get-CimInstance Win32_ComputerSystem | Select-Object TotalPhysicalMemory
        Get-PSDrive -Name (Get-Item $PSScriptRoot).PSDrive.Name | Select-Object Name, Free
        Invoke-RoverPython -V
        Invoke-RoverPython -m pip check
        & $python voice_cli.py --list-devices
        return
    }

    $modelRoot = Join-Path $env:LOCALAPPDATA 'ROVER\models'
    $whisper = Join-Path $modelRoot "whisper-$WhisperModel"
    $voices = Join-Path $modelRoot 'piper'
    $voicePath = Join-Path $voices "$Voice.onnx"
    if ($InstallVoice) {
        New-Item -ItemType Directory -Force -Path $voices | Out-Null
        Invoke-RoverPython -m pip install 'piper-tts>=1.5,<2'
        Invoke-RoverPython -m piper.download_voices --download-dir $voices $Voice
        return
    }
    if ($SampleVoice) {
        $samplePath = Join-Path $modelRoot "$Voice-sample.wav"
        $sample = 'from pathlib import Path; from rover.audio.tts import PiperTTS; import sys; ' +
            'Path(sys.argv[2]).write_bytes(PiperTTS(sys.argv[1]).synthesize(sys.argv[3]))'
        $line = "Hey! Good to see you again. How's your day going?"
        Invoke-RoverPython -c $sample $voicePath $samplePath $line
        Write-Host $samplePath
        return
    }
    if ($Setup) {
        New-Item -ItemType Directory -Force -Path $voices | Out-Null
        Invoke-RoverPython -m pip install -r requirements-voice.txt `
            -r requirements-whisper.txt -r requirements-piper.txt
        Invoke-RoverPython -c "from openwakeword.utils import download_models as d; d(['hey_jarvis'])"
        $download = 'from faster_whisper.utils import download_model; import sys; ' +
            'download_model(sys.argv[1], output_dir=sys.argv[2])'
        Invoke-RoverPython -c $download $WhisperModel $whisper
        Invoke-RoverPython -m piper.download_voices --download-dir $voices $Voice
        Invoke-RoverPython -m pip check
        return
    }

    if (!(Test-Path -LiteralPath $voicePath) -and !$PSBoundParameters.ContainsKey('Voice')) {
        $existing = Join-Path $voices 'en_US-ljspeech-medium.onnx'
        if (Test-Path -LiteralPath $existing) {
            Write-Host '[VOICE] Ryan is not installed. Using the existing LJSpeech voice.'
            Write-Host '[VOICE] Run this launcher with -InstallVoice to download Ryan.'
            $voicePath = $existing
        }
    }
    $invariant = [Globalization.CultureInfo]::InvariantCulture
    $voiceArgs = @('voice_cli.py', '--whisper-model', $whisper, '--piper-model', $voicePath,
        '--whisper-threads', $Threads, '--endpoint-ms', $EndpointMs,
        '--vad-threshold', $VadThreshold, '--min-speech-ms', $MinSpeechMs,
        '--wake-threshold', $WakeThreshold.ToString($invariant),
        '--speech-start-seconds', $SpeechStartSeconds.ToString($invariant))
    if ($PSBoundParameters.ContainsKey('FollowupSeconds')) {
        $voiceArgs += @('--followup-seconds', $FollowupSeconds.ToString($invariant))
    }
    if ($VerboseAudio) { $voiceArgs += '--verbose' }
    if ($WakeBeep) { $voiceArgs += '--wake-beep' }
    if ($InputDevice) { $voiceArgs += @('--input-device', $InputDevice) }
    if ($OutputDevice) { $voiceArgs += @('--output-device', $OutputDevice) }
    if ($Local) { $voiceArgs += '--local' }

    $savedKey = $env:GEMINI_API_KEY
    $savedModel = $env:ROVER_MODEL
    try {
        if ($Online) {
            $voiceArgs += '--online'
            if (!$env:ROVER_MODEL) { $env:ROVER_MODEL = 'gemini-3.1-flash-lite' }
            if (!$env:GEMINI_API_KEY) {
                $secret = Read-Host 'Google AI Studio API key (hidden, session only)' -AsSecureString
                $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
                try {
                    $env:GEMINI_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
                } finally {
                    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
                }
            }
        }
        Invoke-RoverPython @voiceArgs
    } finally {
        $env:GEMINI_API_KEY = $savedKey
        $env:ROVER_MODEL = $savedModel
    }
} finally {
    Pop-Location
}
