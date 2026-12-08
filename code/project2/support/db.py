"""SQLite storage. Money is stored as whole paise (integers), never as floating point."""
import datetime as dt
import sqlite3
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
  id TEXT PRIMARY KEY, customer_id TEXT NOT NULL, item TEXT NOT NULL,
  amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
  status TEXT NOT NULL CHECK (status IN ('shipped','delivered')), delivered_on TEXT);
CREATE TABLE IF NOT EXISTS refunds (
  id INTEGER PRIMARY KEY, order_id TEXT NOT NULL UNIQUE REFERENCES orders(id),
  customer_id TEXT NOT NULL, amount_paise INTEGER NOT NULL, reason TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected')),
  decided_by TEXT);
CREATE TABLE IF NOT EXISTS tickets (id INTEGER PRIMARY KEY, customer_id TEXT NOT NULL, summary TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY, customer_id TEXT NOT NULL, conversation_id TEXT NOT NULL,
  role TEXT NOT NULL, content TEXT NOT NULL);
"""


class Database:
    def __init__(self, path: str):
        self.path = path
        with self.connect() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:                 # commit on success, roll back on error
                yield db
        finally:
            db.close()

    def seed(self, today: dt.date | None = None) -> None:
        """Made-up sample orders, with dates relative to today."""
        today = today or dt.date.today()
        ago = lambda days: (today - dt.timedelta(days=days)).isoformat()
        rows = [("A100", "cust-asha", "Wireless mouse", 149900, "delivered", ago(3)),
                ("A101", "cust-asha", "Laptop stand", 229900, "shipped", None),
                ("A102", "cust-asha", "Keyboard", 349900, "delivered", ago(20)),
                ("B200", "cust-ravi", "Headphones", 499900, "delivered", ago(2))]
        with self.connect() as db:
            db.executemany("INSERT OR IGNORE INTO orders VALUES (?,?,?,?,?,?)", rows)
