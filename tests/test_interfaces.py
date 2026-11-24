from rover import Brain, Memory
from rover.audio.pipeline import State, VoicePipeline
from rover.interfaces import TouchDetected, UserRecognized
from rover.sim_controller import SimController


def test_recognition_events_and_safety():
    memory = Memory(':memory:')
    try:
        controller = SimController()
        brain = Brain(memory, controller=controller, clock=lambda: 1)
        brain.set_user('alex')
        brain.respond('My name is Alex.')
        assert 'Alex' in brain.handle_event(UserRecognized('alex'))
        assert brain.handle_event(UserRecognized('alex')) is None
        assert 'Alex' not in brain.handle_event(UserRecognized('sam'))
        brain.respond('Do not look left.')
        assert not controller.log
        assert 'rejected' in brain.respond('Look left.')
        controller.safe = True
        assert 'accepted' in brain.respond('Look center.')
        assert controller.request('run shell') is False
        changes = []
        pipeline = VoicePipeline(brain, None, None, lambda _: False, on_state=changes.append)
        assert pipeline.post_event(TouchDetected())
        pipeline.process_event()
        assert changes == [State.LISTENING]
    finally:
        memory.close()


def test_identity_change_discards_pending_capture():
    memory = Memory(':memory:')
    try:
        brain = Brain(memory)
        speech = []

        class TTS:
            def speak(self, text):
                speech.append(text)

        pipeline = VoicePipeline(brain, None, TTS(), lambda _: False)
        pipeline.post_event(TouchDetected())
        pipeline.process_event()
        pipeline.feed(bytes(2560))
        pipeline.post_event(UserRecognized('alex'))
        pipeline.process_event()
        assert brain.user_id == 'alex'
        assert not pipeline.frames
        assert pipeline.state == State.IDLE
        assert speech == ['Hi!']
    finally:
        memory.close()
