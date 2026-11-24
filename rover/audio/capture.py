import time


def run_microphone(pipeline):
    import sounddevice as sd

    try:
        sd.check_input_settings(samplerate=16000, channels=1, dtype='int16')
        sd.query_devices(kind='output')
        _capture(pipeline, sd)
    except sd.PortAudioError as exc:
        raise RuntimeError(f'Audio device unavailable or disconnected: {exc}') from exc


def _capture(pipeline, sd):
    # Pause capture before transcription and playback; reopen to discard stale audio.
    original = pipeline.stt
    stream = sd.RawInputStream(samplerate=16000, channels=1, dtype='int16', blocksize=1280)

    class PausingSTT:
        def transcribe(self, pcm):
            stream.abort()
            return original.transcribe(pcm)

    pipeline.stt = PausingSTT()
    try:
        _read_loop(pipeline, stream)

    finally:
        pipeline.stt = original
        stream.close()


def _read_loop(pipeline, stream) -> None:
    from rover.audio.pipeline import State
    from rover.runtime import deliver_due

    stream.start()
    pipeline.emit('idle', 'Waiting for wake word.')
    overflows = 0
    while True:
        pipeline.process_event(before_playback=stream.abort)
        if not stream.active:
            time.sleep(0.15)
            stream.start()
        if pipeline.state == State.IDLE and pipeline.brain.companion.due():
            stream.abort()
            deliver_due(
                pipeline.brain.companion, lambda label: pipeline.speak_idle('Reminder: ' + label)
            )
            if hasattr(pipeline.wake, 'reset'):
                pipeline.wake.reset()
            time.sleep(0.15)
            stream.start()
        frame, overflow = stream.read(1280)
        if overflow:
            overflows += 1
            pipeline.emit('audio', 'Microphone overflow. Restarting capture.')
            pipeline.reset_capture()
            if overflows >= 3:
                raise RuntimeError(
                    'Repeated microphone overflow. Close other audio apps and retry.'
                )
            stream.abort()
            stream.start()
            continue
        overflows = 0
        pipeline.feed(bytes(frame))
        if not stream.active:
            time.sleep(0.15)
            stream.start()
