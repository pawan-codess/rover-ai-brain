from rover import Memory
from rover.memory_language import memory_intent, relevant_facts


def test_explicit_intent():
    assert memory_intent('Remember my name is Alex.') == ('save', 'name', 'Alex')
    assert memory_intent('What is my name?') == ('recall', 'name', None)
    assert memory_intent('My name is Alex') == ('save', 'name', 'Alex')


def test_retrieval():
    m = Memory(':memory:')
    try:
        m.remember('favorite food', 'momo')
        m.remember('_personality', 'friendly')
        m.remember('city', 'Kathmandu')
        assert relevant_facts(m.db, 'What food do I like?') == [('favorite food', 'momo')]
        assert relevant_facts(m.db, 'personality') == []
    finally:
        m.close()
