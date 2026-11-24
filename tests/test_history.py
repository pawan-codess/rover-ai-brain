from rover import Brain, Memory
from rover.config import Config


def test_history_restart_isolation_and_clear(tmp_path):
    path = tmp_path / 'history.db'
    config = Config(history_turns=2, history_retention=2)
    memory = Memory(path)
    brain = Brain(memory, config=config, clock=lambda: 1000)
    brain.respond('remember color = blue')
    brain.respond('time')
    brain.respond('recall color')
    brain.set_user('alex')
    assert brain.history == []
    brain.respond('hello')
    memory.close()
    memory = Memory(path)
    try:
        brain = Brain(memory, config=config)
        assert [text for role, text in brain.history if role == 'user'] == ['time', 'recall color']
        assert memory.db.execute('SELECT count(*) FROM conversation').fetchone() == (6,)
        displayed = brain.respond('Show history.')
        assert '1970-01-01 06:01:40 +0545 You: time' in displayed
        assert 'hello' not in displayed
        assert brain.respond('Forget our conversation.') == 'Conversation history cleared.'
        assert memory.recall('color') == 'blue'
        assert brain.history == []
        brain.set_user('alex')
        assert brain.history[0] == ('user', 'hello')
        brain.set_user(None)
        assert brain.history == []
    finally:
        memory.close()


def test_history_can_be_memory_only():
    memory = Memory(':memory:')
    try:
        brain = Brain(memory, config=Config(history_retention=0))
        brain.respond('time')
        assert len(brain.history) == 2
        assert memory.conversation('default', 2) == []
    finally:
        memory.close()


def test_file_wal_reopens_with_complete_turns(tmp_path):
    path = tmp_path / 'history.db'
    memory = Memory(path)
    assert memory.db.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'
    assert memory.db.execute('PRAGMA synchronous').fetchone()[0] == 1
    brain = Brain(memory)
    memory.remember('food', 'momo')
    replies = [(question, brain.respond(question)) for question in ('time', 'recall food')]
    memory.close()
    reopened = Memory(path)
    try:
        assert reopened.recall('food') == 'momo'
        assert reopened.conversation('default', 6) == [
            item for question, answer in replies for item in (('user', question), ('model', answer))
        ]
    finally:
        reopened.close()
