import time

from rover.audio.wake import WAKE_FRAME_SAMPLES, WAKE_SAMPLE_RATE


def run_microphone(pipeline, *, wake_beep=False, stop=None):
    import sounddevice as sd

    recovering = False

    def connected():
        nonlocal recovering
        recovering = False

    while stop is None or not stop():
        try:
            sd.check_input_settings(samplerate=WAKE_SAMPLE_RATE, channels=1, dtype='int16')
            _capture(pipeline, sd, wake_beep, stop, connected)
            return
        except sd.PortAudioError as exc:
            if not pipeline.recover:
                raise RuntimeError(f'Audio input disconnected: {exc}') from exc
            pipeline.reset_capture()
            if not recovering:
                pipeline.recovery_notice(
                    'I can’t hear you right now, so please reconnect my microphone.'
                )
                recovering = True
            time.sleep(1)


def _capture(pipeline, sd, wake_beep=False, stop=None, connected=lambda: None):
    # Pause capture before transcription and playback; reopen to discard stale audio.
    original = pipeline.stt
    stream = sd.RawInputStream(
        samplerate=WAKE_SAMPLE_RATE, channels=1, dtype='int16', blocksize=WAKE_FRAME_SAMPLES
    )

    class PausingSTT:
        def transcribe(self, pcm):
            stream.abort()
            return original.transcribe(pcm)

    original_ack = pipeline.acknowledge_wake
    if wake_beep:
        pipeline.acknowledge_wake = lambda: _acknowledge(pipeline, stream)
    pipeline.stt = PausingSTT()
    try:
        _read_loop(pipeline, stream, stop, connected)

    finally:
        pipeline.acknowledge_wake = original_ack
        pipeline.stt = original
        stream.close()


def _acknowledge(pipeline, stream) -> None:
    from rover.audio.tts import play_wake_beep

    stream.abort()
    try:
        play_wake_beep()
    except RuntimeError:
        pipeline.emit('error', 'Wake chime playback failed. Check the output device.')
    finally:
        pipeline.wake.reset()
        time.sleep(0.15)
        stream.start()


def _read_loop(pipeline, stream, stop, connected=lambda: None) -> None:
    from rover.audio.pipeline import State
    from rover.runtime import deliver_due

    stream.start()
    pipeline.emit('idle', 'Waiting for wake word.')
    overflows = 0
    while stop is None or not stop():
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
        frame, overflow = stream.read(WAKE_FRAME_SAMPLES)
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
        connected()
        pipeline.feed(bytes(frame))
        if not stream.active:
            time.sleep(0.15)
            stream.start()
