import queue
import threading


def deliver_due(companion, notify):
    """Acknowledge only after delivery; failed notifications remain pending."""
    for reminder_id, label in companion.due():
        notify(label)
        companion.acknowledge(reminder_id)


TEXT_HELP = """Talk to the companion or try:
  time, hello, tell me a joke
  My favorite food is momo. | What is my favorite food? | Forget my favorite food.
  Remind me to study. | Make it 10 minutes. | Every day at 8 am remind me to stretch.
  List reminders | Cancel reminder 1
  Call yourself Milo | Personality playful | Style Use short rhymes | Style reset
  Show history | Clear history | Forget our conversation
  Look left | Look right | Look center | Stop moving (requires an independent controller)
  Quit or exit
Time, memory, reminders, and small talk work offline."""


def text_loop(brain, read=input, write=print):
    """Only the SQLite-owning thread responds and delivers reminders."""
    messages = queue.Queue(maxsize=1)
    permits = queue.Queue(maxsize=1)
    stopped = threading.Event()

    def reader():
        while not stopped.is_set():
            permits.get()
            if stopped.is_set():
                return
            try:
                text = read('You: ')
            except (EOFError, KeyboardInterrupt, StopIteration):
                messages.put(None)
                return
            messages.put(text)

    threading.Thread(target=reader, daemon=True).start()
    try:
        while True:
            deliver_due(brain.companion, lambda label: write('ROVER reminder: ' + label))
            permits.put_nowait(True)
            while True:
                try:
                    text = messages.get(timeout=0.25)
                    break
                except queue.Empty:
                    deliver_due(brain.companion, lambda label: write('\nROVER reminder: ' + label))
            if text is None or text.strip().lower() in ('exit', 'quit'):
                return
            write('ROVER: ' + brain.respond(text))
    except KeyboardInterrupt:
        return
    finally:
        stopped.set()
        try:
            permits.put_nowait(False)
        except queue.Full:
            pass
