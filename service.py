"""A command and its activity entries commit or roll back together."""
import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from typing import Protocol

from domain import Entry, STATES, compare
from formats import MarkdownReport, TextReport


def read(db, key):
    row = db.execute("SELECT payload, status FROM debriefs WHERE id=?", (key,)).fetchone()
    if not row:
        raise LookupError("Debrief not found.")
    history = db.execute("SELECT action, at FROM events WHERE debrief_id=? ORDER BY id",
                         (key,)).fetchall()
    return dict(id=key, status=row[1], **json.loads(row[0]),
                history=[dict(action=action, at=at) for action, at in history])


class Command(Protocol):
    def execute(self, db) -> tuple[int, str]: ...


@dataclass(frozen=True)
class SaveComparison:
    entry: Entry

    def execute(self, db):
        payload = json.dumps(compare(self.entry))
        cursor = db.execute("INSERT INTO debriefs(payload, status) VALUES (?, 'open')", (payload,))
        return cursor.lastrowid, "created"


@dataclass(frozen=True)
class ChangeReview:
    key: int
    action: str

    def execute(self, db):
        current = STATES[read(db, self.key)["status"]]
        new = current.apply(self.action)
        db.execute("UPDATE debriefs SET status=? WHERE id=?", (new.name, self.key))
        return self.key, "reviewed" if new.name == "reviewed" else "reopened"


# Observer. Commands report events without depending on the activity table.
def record_activity(db, key, action):
    db.execute("INSERT INTO events(debrief_id, action) VALUES (?, ?)", (key, action))


class Debriefs:
    """Facade shared by the form, CSV import, history and export routes."""
    def __init__(self, path):
        self.path = path
        self.observers = []
        self.subscribe(record_activity)
        with closing(sqlite3.connect(path)) as db:
            db.executescript("""
              CREATE TABLE IF NOT EXISTS debriefs(
                id INTEGER PRIMARY KEY, payload TEXT NOT NULL, status TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS events(
                id INTEGER PRIMARY KEY, debrief_id INTEGER REFERENCES debriefs(id),
                action TEXT NOT NULL, at TEXT DEFAULT CURRENT_TIMESTAMP);
              CREATE INDEX IF NOT EXISTS by_debrief ON events(debrief_id);
            """)

    def subscribe(self, observer):
        self.observers.append(observer)

    def run(self, command: Command):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")  # Serialize the read/transition/write sequence.
            key, event = command.execute(db)
            for observer in self.observers:
                observer(db, key, event)
            return read(db, key)

    def get(self, key):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("BEGIN")
            return read(db, key)

    def recent(self):
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute("SELECT id, payload, status FROM debriefs ORDER BY id DESC LIMIT 20")
            return [dict(id=key, **json.loads(payload), status=status)
                    for key, payload, status in rows]

    def export(self, key, kind):
        return {"txt": TextReport, "md": MarkdownReport}[kind]().render(self.get(key))
