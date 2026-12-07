from __future__ import annotations
import sqlite3
from contextlib import contextmanager
from app.config import DB_PATH

SCHEMA = '''
CREATE TABLE IF NOT EXISTS axes (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  pos REAL NOT NULL,
  soft_min REAL NOT NULL,
  soft_max REAL NOT NULL,
  vel_limit REAL NOT NULL,
  state TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS commands (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  axis_id TEXT NOT NULL,
  kind TEXT NOT NULL,
  target REAL,
  speed REAL,
  status TEXT NOT NULL,
  note TEXT DEFAULT '',
  batch_id INTEGER
);
CREATE TABLE IF NOT EXISTS batch_policy (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  mode TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS batches (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  status TEXT NOT NULL,
  mode_at_estop TEXT DEFAULT '',
  done_axes TEXT DEFAULT '',
  pending_axes TEXT DEFAULT '',
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS batch_members (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  batch_id INTEGER NOT NULL,
  axis_id TEXT NOT NULL,
  pre_pos REAL NOT NULL,
  target REAL NOT NULL,
  mid_pos REAL,
  status TEXT NOT NULL,
  command_id INTEGER
);
CREATE TABLE IF NOT EXISTS segments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  axis_id TEXT NOT NULL,
  waypoints TEXT NOT NULL,
  status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS policy (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  soft_limit TEXT NOT NULL,
  speed_cap TEXT NOT NULL,
  estop_clears_queue INTEGER NOT NULL,
  require_interlock INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS estop (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  engaged INTEGER NOT NULL,
  reason TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS interlocks (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  closed INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS half_cut (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  command_id INTEGER,
  phase TEXT NOT NULL,
  note TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  at TEXT NOT NULL DEFAULT (datetime('now')),
  kind TEXT NOT NULL,
  detail TEXT NOT NULL
);
'''


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    try:
        con.execute("ALTER TABLE commands ADD COLUMN batch_id INTEGER")
    except sqlite3.OperationalError:
        pass  # 列已存在
    return con


@contextmanager
def db():
    con = connect()
    try:
        yield con
        con.commit()
    finally:
        con.close()


def rows(con, sql, args=()):
    return [dict(r) for r in con.execute(sql, args).fetchall()]


def one(con, sql, args=()):
    r = con.execute(sql, args).fetchone()
    return dict(r) if r else None


def log(con, kind: str, detail: str) -> None:
    con.execute("INSERT INTO events(kind, detail) VALUES (?, ?)", (kind, detail))
