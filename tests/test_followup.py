from rover import Brain, Memory


def test_reminder_followups():
    memory = Memory(':memory:')
    try:
        now = [1000]
        brain = Brain(memory, clock=lambda: now[0])
        assert brain.respond('Remind me to study.') == 'When should I remind you?'
        assert brain.respond('Make it 10 minutes.') == 'Reminder 1 saved.'
        assert 'replace' in brain.respond('What about tomorrow?')
        assert memory.db.execute('SELECT due,label FROM reminders').fetchall() == [(1600, 'study')]
        brain.respond('Remind me to stretch.')
        now[0] += 91
        assert 'saved' not in brain.respond('Make it 10 minutes.')
        brain.respond('Remind me to stretch.')
        brain.set_user('alex')
        assert 'saved' not in brain.respond('Make it 10 minutes.')
    finally:
        memory.close()
