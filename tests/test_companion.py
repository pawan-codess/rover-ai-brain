import sqlite3

from rover.reminders import Companion


class Memory:
    def __init__(self, path=':memory:'):
        self.db = sqlite3.connect(path)
        self.values = {}

    def remember(self, key, value):
        self.values[key] = value


def test_reminder(tmp_path):
    now = [1000]
    m = Memory(tmp_path / 'test.db')
    c = Companion(m, clock=lambda: now[0])
    assert (
        c.command('remind me in 2 minutes to study')
        == 'Okay, I’ll remind you to study at 6:03:40 am.'
    )
    assert not c.due()
    m.db.close()
    c = Companion(Memory(tmp_path / 'test.db'), clock=lambda: now[0])
    now[0] += 120
    assert c.due() == [(1, 'study')]
    c.acknowledge(1)
    assert not c.due()


def test_cancel():
    c = Companion(Memory())
    assert 'Choose' in c.command('remind me in 0 minutes to study')
    c.command('remind me in 1 minute to study')
    assert 'study' in c.command('list reminders')
    assert c.command('cancel reminder 1') == 'Reminder cancelled.'
    assert c.command('list reminders') == 'No reminders.'


def test_safety():
    class Controller:
        def request(self, command):
            return command == 'stop'

    c = Companion(Memory(), Controller())
    assert 'rejected' in c.command('look left')
    assert 'accepted' in c.command('stop moving')
    assert c.command('run shell') is None
    assert 'not connected' in Companion(Memory()).command('look left')


def test_personality():
    m = Memory()
    c = Companion(m)
    assert c.command('personality playful') == "Alright, I'll be a little more playful from now on."
    assert m.values['_personality'] == 'playful'
