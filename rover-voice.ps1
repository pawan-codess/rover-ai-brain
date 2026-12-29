param(
    [switch]$Inspect,
    [switch]$Setup,
    [switch]$Online,
    [switch]$BenchmarkCloud,
    [switch]$CheckCloud,
    [switch]$Preflight,
    [string]$GroqModel,
    [string]$VocabularyFile,
    [switch]$TestJarvis,
    [ValidateSet('gemini', 'groq', 'local')]
    [string]$Cloud,
    [ValidateSet('gemini', 'groq')]
    [string]$BackupCloud,
    [switch]$InstallVoice,
    [switch]$SampleVoice,
    [switch]$VerboseAudio,
    [switch]$WakeBeep,
    [ValidateSet('en_US-ryan-medium', 'en_US-ryan-low', 'en_GB-alan-low', 'en_US-ljspeech-medium')]
    [string]$Voice = 'en_US-ryan-medium',
    [ValidateRange(0.01, 1.0)]
    [double]$WakeThreshold = 0.5,
    [ValidateRange(1, 5)]
    [int]$WakeConsecutive = 1,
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

$launcherArgs = @('-m', 'tools.voice_launcher')
foreach ($option in @{
    Inspect = 'inspect'; Setup = 'setup'; Online = 'online'
    BenchmarkCloud = 'benchmark-cloud'; CheckCloud = 'check-cloud'; Preflight = 'preflight'
    TestJarvis = 'test-jarvis'; InstallVoice = 'install-voice'; SampleVoice = 'sample-voice'
    VerboseAudio = 'verbose'; WakeBeep = 'wake-beep'
}.GetEnumerator()) {
    if ($PSBoundParameters[$option.Key]) { $launcherArgs += "--$($option.Value)" }
}

$invariant = [Globalization.CultureInfo]::InvariantCulture
foreach ($option in @{
    Cloud = 'cloud'; BackupCloud = 'backup-cloud'; GroqModel = 'groq-model'
    VocabularyFile = 'vocabulary-file'; Voice = 'voice'; WhisperModel = 'whisper-profile'
    WakeThreshold = 'wake-threshold'; WakeConsecutive = 'wake-consecutive'
    FollowupSeconds = 'followup-seconds'; EndpointMs = 'endpoint-ms'
    VadThreshold = 'vad-threshold'; MinSpeechMs = 'min-speech-ms'
    SpeechStartSeconds = 'speech-start-seconds'; Threads = 'whisper-threads'
    InputDevice = 'input-device'; OutputDevice = 'output-device'
}.GetEnumerator()) {
    if ($PSBoundParameters.ContainsKey($option.Key)) {
        $value = $PSBoundParameters[$option.Key]
        $launcherArgs += @("--$($option.Value)", [Convert]::ToString($value, $invariant))
    }
}

Push-Location $PSScriptRoot
try {
    & $python @launcherArgs
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
