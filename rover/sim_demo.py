"""Run a synthetic integration demonstration without devices or model files."""

import struct

from rover import Brain, Memory
from rover.audio.pipeline import VoicePipeline
from rover.interfaces import GestureDetected, UserRecognized
from rover.sim_controller import SimController


class DemoSpeech:
    def transcribe(self, pcm):
        return 'look left'

    def speak(self, text):
        print(text)


def main():
    memory = Memory(':memory:')
    try:
        controller = SimController()
        brain = Brain(memory, controller=controller)
        brain.set_user('alex')
        brain.respond('My name is Alex.')
        speech = DemoSpeech()
        pipeline = VoicePipeline(
            brain,
            speech,
            speech,
            lambda _: False,
            silence_frames=2,
            on_state=lambda state: print(state.value),
        )
        for event in (UserRecognized('alex'), UserRecognized('sam'), GestureDetected('wave')):
            pipeline.post_event(event)
            pipeline.process_event()
        pipeline.feed(struct.pack('<h', 3000) * 1280)
        pipeline.feed(bytes(2560))
        pipeline.feed(bytes(2560))
        controller.safe = True
        print(brain.respond('look center'))
        print(controller.log)
    finally:
        memory.close()


if __name__ == '__main__':
    main()
