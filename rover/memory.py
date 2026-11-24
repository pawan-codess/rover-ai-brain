import sqlite3
from collections.abc import Iterator
from pathlib import Path

from rover.memory_language import normalize_key


class Memory:
    def __init__(self, path: str | Path) -> None:
        self.db = sqlite3.connect(path)
        # In-memory databases keep their native journal. NORMAL is safe for WAL consistency.
        if self.db.execute('PRAGMA journal_mode=WAL').fetchone()[0] == 'wal':
            self.db.execute('PRAGMA synchronous=NORMAL')
        self.db.execute(
            'CREATE TABLE IF NOT EXISTS conversation ('
            'id INTEGER PRIMARY KEY, user_id TEXT NOT NULL, ts REAL NOT NULL, '
            'role TEXT NOT NULL, text TEXT NOT NULL)'
        )
        self.db.execute('CREATE INDEX IF NOT EXISTS conversation_user ON conversation(user_id,id)')
        self.db.execute(
            'CREATE TABLE IF NOT EXISTS memory (key TEXT PRIMARY KEY, value TEXT NOT NULL)'
        )

        self.db.execute(
            'CREATE TABLE IF NOT EXISTS user_memory ('
            'user_id TEXT, key TEXT, value TEXT NOT NULL, PRIMARY KEY (user_id,key))'
        )
        with self.db:
            if not self.recall('_fact_migration'):
                for key, value in self.db.execute(
                    "SELECT key,value FROM memory WHERE substr(key,1,1) != '_'"
                ):
                    self.db.execute(
                        'INSERT OR IGNORE INTO user_memory VALUES (?,?,?)',
                        ('default', normalize_key(key), value),
                    )
                self.db.execute("INSERT OR IGNORE INTO memory VALUES ('_fact_migration','1')")

    def conversation(self, user_id: str, turns: int) -> list[tuple[str, str]]:
        return [(role, text) for _, role, text in self.recent_conversation(user_id, turns)]

    def recent_conversation(self, user_id: str, turns: int) -> Iterator[tuple[float, str, str]]:
        rows = self.db.execute(
            'SELECT ts,role,text FROM conversation WHERE user_id=? ORDER BY id DESC LIMIT ?',
            (user_id, 2 * turns),
        ).fetchall()
        return reversed(rows)

    def append_turn(self, user_id, timestamp, text, answer, retention):
        with self.db:
            self.db.execute(
                'INSERT INTO conversation (user_id,ts,role,text) VALUES '
                "(?,?,'user',?),(?,?,'model',?)",
                (user_id, timestamp, text, user_id, timestamp, answer),
            )
            self.db.execute(
                'DELETE FROM conversation WHERE user_id=? AND id <= ('
                'SELECT id FROM conversation WHERE user_id=? ORDER BY id DESC LIMIT 1 OFFSET ?)',
                (user_id, user_id, 2 * retention),
            )

            self.db.execute(
                'DELETE FROM conversation WHERE id <= ('
                'SELECT id FROM conversation ORDER BY id DESC LIMIT 1 OFFSET 20000)'
            )

    def clear_conversation(self, user_id: str) -> None:
        with self.db:
            self.db.execute('DELETE FROM conversation WHERE user_id=?', (user_id,))

    def remember(self, key: str, value: str, user_id: str = 'default') -> None:
        with self.db:
            if key.startswith('_'):
                self.db.execute('INSERT OR REPLACE INTO memory VALUES (?, ?)', (key, value))
            else:
                self.db.execute(
                    'INSERT OR REPLACE INTO user_memory VALUES (?,?,?)', (user_id, key, value)
                )
                self.db.execute(
                    'DELETE FROM user_memory WHERE user_id=? AND rowid IN ('
                    'SELECT rowid FROM user_memory WHERE user_id=? '
                    'ORDER BY rowid DESC LIMIT -1 OFFSET 1000)',
                    (user_id, user_id),
                )

    def recall(self, key: str, user_id: str = 'default') -> str | None:
        if key.startswith('_'):
            row = self.db.execute('SELECT value FROM memory WHERE key=?', (key,)).fetchone()
        else:
            row = self.db.execute(
                'SELECT value FROM user_memory WHERE user_id=? AND key=?', (user_id, key)
            ).fetchone()
        return row[0] if row else None

    def forget(self, key: str, user_id: str = 'default') -> None:
        with self.db:
            self.db.execute('DELETE FROM user_memory WHERE user_id=? AND key=?', (user_id, key))

    def facts(self, user_id: str | None) -> list[tuple[str, str]]:
        return self.db.execute(
            'SELECT key,value FROM user_memory WHERE user_id=? ORDER BY rowid DESC LIMIT 10',
            (user_id,),
        ).fetchall()

    def close(self) -> None:
        self.db.close()
