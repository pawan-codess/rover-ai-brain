from rover import Brain, Memory


def test_reminder_followups():
    memory = Memory(':memory:')
    try:
        now = [1000]
        brain = Brain(memory, clock=lambda: now[0])
        assert brain.respond('Remind me to study.') == 'When should I remind you?'
        assert (
            brain.respond('Make it 10 minutes.') == 'Okay, I’ll remind you to study in 10 minutes.'
        )
        assert 'replace' in brain.respond('What about tomorrow?')
        assert memory.db.execute('SELECT due,label FROM reminders').fetchall() == [(1600, 'study')]
        brain.respond('Remind me to stretch.')
        now[0] += 91
        assert 'remind you to' not in brain.respond('Make it 10 minutes.')
        brain.respond('Remind me to stretch.')
        brain.set_user('alex')
        assert 'remind you to' not in brain.respond('Make it 10 minutes.')
    finally:
        memory.close()


def test_reminders_are_visible_only_to_their_owner():
    memory = Memory(':memory:')
    try:
        brain = Brain(memory, clock=lambda: 1000)
        brain.respond('Remind me in 1 minute to study.')
        brain.set_user('alex')
        assert brain.respond('List reminders.') == 'No reminders.'
        assert brain.respond('Cancel reminder 1.') == 'Reminder not found.'
        brain.set_user(None)
        assert 'recognized user' in brain.respond('Remind me in 1 minute to study.')
        brain.set_user('default')
        assert 'study' in brain.respond('List reminders.')
    finally:
        memory.close()
