import json
from contextlib import closing

from rover import Brain, Memory


def test_profile_export_and_confirmed_delete_are_local_and_isolated(tmp_path, monkeypatch):
    monkeypatch.setattr('rover.privacy.export_directory', lambda: tmp_path)
    with closing(Memory(':memory:')) as memory:
        brain = Brain(memory, clock=lambda: 0)
        brain.set_user('alice')
        brain.respond('My favorite food is momo')
        brain.respond('Remind me to study in ten minutes')
        memory.remember('favorite food', 'rice', 'bob')
        assert 'saved facts' in brain.respond('What do you store about me?')
        assert 'exported' in brain.respond('Export my data')
        (export,) = tmp_path.glob('*.json')
        payload = json.loads(export.read_text(encoding='utf-8'))
        assert payload['profile'] == 'alice'
        assert 'momo' in payload['facts'].values()
        assert payload['reminders'][0]['label'] == 'study'
        assert len(payload['history']) == 4
        assert 'confirm delete everything' in brain.respond('Delete everything')
        brain.respond('yes')
        assert memory.facts('alice')
        assert 'before confirming' in brain.respond('Confirm delete everything')
        brain.respond('Delete everything')
        assert 'I deleted' in brain.respond('Confirm delete everything')
        assert brain.history == []
        assert memory.conversation('alice', 10) == []
        assert memory.facts('alice') == []
        assert memory.db.execute('SELECT count(*) FROM reminders').fetchone()[0] == 0
        assert memory.recall('favorite food', 'bob') == 'rice'
        assert export.is_file()


def test_delete_confirmation_expires_and_never_crosses_profiles():
    with closing(Memory(':memory:')) as memory:
        now = [0]
        brain = Brain(memory, clock=lambda: now[0])
        memory.remember('food', 'momo')
        brain.respond('Delete everything')
        now[0] = 91
        assert 'before confirming' in brain.respond('Confirm delete everything')
        brain.respond('Delete everything')
        brain.set_user('alice')
        assert 'before confirming' in brain.respond('Confirm delete everything')
        brain.set_user(None)
        assert 'recognized profile' in brain.respond('Export my data')
        assert memory.recall('food') == 'momo'


def test_delete_default_clears_legacy_fact_copies_and_keeps_shared_settings():
    with closing(Memory(':memory:')) as memory:
        brain = Brain(memory, clock=lambda: 0)
        with memory.db:
            memory.db.execute("INSERT INTO memory VALUES ('food', 'momo')")
        memory.remember('_name', 'Rover')
        brain.respond('Delete everything')
        brain.respond('Confirm delete everything')
        assert memory.db.execute("SELECT key FROM memory WHERE key='food'").fetchone() is None
        assert memory.recall('_name') == 'Rover'
