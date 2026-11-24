import json
from pathlib import Path


class VoskSTT:
    def __init__(self, model_path: str | Path) -> None:
        if not Path(model_path).is_dir():
            raise ValueError(f'Vosk model directory is missing: {model_path}')
        from vosk import KaldiRecognizer, Model

        self.model = Model(str(model_path))
        self.recognizer = KaldiRecognizer

    def transcribe(self, pcm: bytes) -> str:
        recognizer = self.recognizer(self.model, 16000)
        parts = []
        for start in range(0, len(pcm), 8000):
            if recognizer.AcceptWaveform(pcm[start : start + 8000]):
                parts.append(json.loads(recognizer.Result()).get('text', ''))
        parts.append(json.loads(recognizer.FinalResult()).get('text', ''))
        return ' '.join(filter(None, parts))


def load_vocabulary(path: str | Path) -> str:
    with Path(path).open('rb') as source:
        contents = source.read(4097)
    if len(contents) > 4096:
        raise ValueError('Vocabulary file exceeds 4 KiB.')
    entries = [
        line.strip()
        for line in contents.decode('utf-8-sig').splitlines()
        if line.strip() and not line.lstrip().startswith('#')
    ]
    text = ', '.join(entries)
    if len(entries) > 32 or len(text) > 512:
        raise ValueError('Use up to 32 vocabulary phrases totaling at most 512 characters.')
    return text


class WhisperSTT:
    def __init__(
        self,
        model_path: str | Path,
        threads: int = 2,
        *,
        vocabulary: str = '',
        hint_mode='hotwords',
    ) -> None:
        if not 1 <= threads <= 16:
            raise ValueError('Whisper threads must be between 1 and 16.')
        path = Path(model_path).resolve()
        for filename in ('model.bin', 'config.json', 'tokenizer.json'):
            if not (path / filename).is_file():
                raise ValueError(f'Whisper model is missing {filename} in {path}.')
        from faster_whisper import WhisperModel

        if hint_mode not in ('hotwords', 'initial_prompt'):
            raise ValueError('Unknown vocabulary hint mode.')
        self.hints = {hint_mode: vocabulary} if vocabulary else {}
        self.model = WhisperModel(
            str(path), device='cpu', compute_type='int8', cpu_threads=threads, local_files_only=True
        )

    def transcribe(self, pcm: bytes) -> str:
        import numpy as np

        samples = np.frombuffer(pcm, dtype='<i2').astype(np.float32) / 32768
        segments, _ = self.model.transcribe(
            samples, language='en', beam_size=1, condition_on_previous_text=False, **self.hints
        )
        return ' '.join(segment.text.strip() for segment in segments).strip()
