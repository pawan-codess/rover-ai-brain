from rover import Brain, Memory


def test_persistent_identity(tmp_path):
    path = tmp_path / 'settings.db'
    memory = Memory(path)
    brain = Brain(memory)
    brain.respond('Call yourself Milo.')
    brain.respond('Personality playful.')
    brain.respond('Style Use short rhymes.')
    memory.close()
    memory = Memory(path)
    try:
        brain = Brain(memory)
        assert brain.respond('Who are you?') == 'I am Milo, your tabletop companion.'
        assert brain.respond('Hi') == 'Hey! Happy to see you.'
        assert memory.recall('_style') == 'Use short rhymes'
        brain.respond('Personality concise')
        assert brain.respond('Hi') == 'Hello.'
    finally:
        memory.close()
