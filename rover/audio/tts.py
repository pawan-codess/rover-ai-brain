import io
import math
import re
import struct
import subprocess
import wave
from pathlib import Path


def play_wav(data: bytes, *, on_start=None) -> None:
    import sounddevice as sd

    try:
        with (
            wave.open(io.BytesIO(data)) as audio,
            sd.RawOutputStream(
                samplerate=audio.getframerate(),
                channels=audio.getnchannels(),
                dtype='int16',
            ) as stream,
        ):
            while chunk := audio.readframes(1024):
                if on_start is not None:
                    on_start()
                    on_start = None
                stream.write(chunk)
    except sd.PortAudioError as exc:
        raise RuntimeError('Speaker playback failed. Check the output device.') from exc


def play_wake_beep() -> None:
    buffer = io.BytesIO()
    count = 1280
    samples = (
        int(1800 * math.sin(2 * math.pi * 660 * i / 16000) * math.sin(math.pi * i / count))
        for i in range(count)
    )
    with wave.open(buffer, 'wb') as wav:
        wav.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
        wav.writeframes(struct.pack(f'<{count}h', *samples))
    play_wav(buffer.getvalue())


class EspeakTTS:
    def __init__(self, executable='espeak', voice='en', rate=175):
        if not re.fullmatch(r'[A-Za-z0-9_+.-]{1,40}', voice) or voice in ('.', '..'):
            raise ValueError('Invalid eSpeak voice name.')
        if not 80 <= rate <= 300:
            raise ValueError('eSpeak speech rate must be between 80 and 300.')
        self.executable, self.voice, self.rate = executable, voice, rate

    def synthesize(self, text: str) -> bytes:
        return subprocess.run(
            [self.executable, '-v', self.voice, '-s', str(self.rate), '--stdout', '--stdin'],
            input=text[:2000].encode(),
            stdout=subprocess.PIPE,
            check=True,
            timeout=30,
        ).stdout

    def speak(self, text: str) -> None:
        play_wav(self.synthesize(text))


class PiperTTS:
    def __init__(self, model):
        path = Path(model)
        if not path.is_file() or not Path(str(path) + '.json').is_file():
            raise ValueError(
                f'Piper requires an ONNX voice and its adjacent .onnx.json file: {path}'
            )
        from piper import PiperVoice

        self.voice = PiperVoice.load(str(path))

    def synthesize(self, text: str) -> bytes:
        out = io.BytesIO()
        with wave.open(out, 'wb') as wav:
            self.voice.synthesize_wav(text[:2000], wav)
        return out.getvalue()

    def speak(self, text: str) -> None:
        play_wav(self.synthesize(text))
