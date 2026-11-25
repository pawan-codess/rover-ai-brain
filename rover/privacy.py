"""Local, profile-scoped privacy operations."""

import json
import os
import tempfile
from pathlib import Path


def export_directory() -> Path:
    data = Path(os.environ.get('LOCALAPPDATA') or Path.home() / '.local' / 'share')
    return data / 'ROVER' / 'exports'


def export_profile(db, user_id: str) -> Path:
    # All reads use one SQLite snapshot, even if another process is writing.
    with db:
        db.execute('BEGIN')
        facts = db.execute(
            'SELECT key,value FROM user_memory WHERE user_id=? ORDER BY key', (user_id,)
        ).fetchall()
        history = db.execute(
            'SELECT ts,role,text FROM conversation WHERE user_id=? ORDER BY id', (user_id,)
        ).fetchall()
        reminders = db.execute(
            'SELECT id,due,label,repeat FROM reminders WHERE user_id=? ORDER BY id', (user_id,)
        ).fetchall()
    payload = {
        'profile': user_id,
        'facts': dict(facts),
        'history': [
            {'timestamp': stamp, 'role': role, 'text': text} for stamp, role, text in history
        ],
        'reminders': [
            {'id': index, 'due': due, 'label': label, 'repeat': repeat}
            for index, due, label, repeat in reminders
        ],
    }
    directory = export_directory()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode='w',
            encoding='utf-8',
            prefix='rover-',
            suffix='.json',
            dir=directory,
            delete=False,
        ) as output:
            path = Path(output.name)
            json.dump(payload, output, ensure_ascii=False, indent=2)
            output.write('\n')
    except OSError:
        if path is not None:
            path.unlink(missing_ok=True)
        raise
    return path


def delete_profile(db, user_id: str) -> None:
    with db:
        db.execute('DELETE FROM conversation WHERE user_id=?', (user_id,))
        db.execute('DELETE FROM user_memory WHERE user_id=?', (user_id,))
        db.execute('DELETE FROM reminders WHERE user_id=?', (user_id,))
        if user_id == 'default':
            # Older databases retain original copies after migrating default facts.
            db.execute("DELETE FROM memory WHERE substr(key,1,1) != '_'")
