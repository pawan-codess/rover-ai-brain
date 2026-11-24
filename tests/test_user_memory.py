import sqlite3

from rover import Brain, Memory


def test_user_memory_migration_and_isolation(tmp_path):
    path = tmp_path / 'old.db'
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE memory (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
        db.execute("INSERT INTO memory VALUES ('name','Legacy')")
    memory = Memory(path)
    try:
        brain = Brain(memory)
        assert brain.respond('What is my name?') == 'Legacy'
        brain.set_user('alex')
        assert 'no saved' in brain.respond('What is my name?')
        assert brain.respond('My favourite food is momo.') == "Got it. I'll remember that."
        brain.respond('My favorite food is dal bhat.')
        assert brain.respond('What is my favourite food?') == 'dal bhat'
        assert 'dal bhat' in brain.respond('What do you know about me?')
        assert 'secrets' in brain.respond('My password is secret.')
        brain.set_user(None)
        assert 'recognized' in brain.respond('Recall name')
        brain.set_user('alex')
        brain.respond('Forget my favourite food.')
        assert 'no saved' in brain.respond('What is my favourite food?')
    finally:
        memory.close()
