"""Safe queries and transactions from Python. Needs the fdenotes-pg container.
Run: python code/ch03/from_python.py"""
import os
import threading

import psycopg

DSN = os.environ.get("DATABASE_URL", "postgresql://postgres:dev@127.0.0.1:5499/notes")

with psycopg.connect(DSN, autocommit=True) as db:
    db.execute("DROP TABLE IF EXISTS demo_accounts")
    db.execute("CREATE TABLE demo_accounts (id int PRIMARY KEY, owner text, balance int CHECK (balance >= 0))")
    db.execute("INSERT INTO demo_accounts VALUES (1,'asha',100), (2,'ravi',100)")

    # --- SQL injection vs parameters ---
    evil = "x' OR '1'='1"
    unsafe = db.execute(f"SELECT owner FROM demo_accounts WHERE owner = '{evil}'").fetchall()   # NEVER
    safe = db.execute("SELECT owner FROM demo_accounts WHERE owner = %s", (evil,)).fetchall()
    print("string formatting returned", len(unsafe), "rows; parameters returned", len(safe))

# --- A transaction: both updates happen, or neither ---
with psycopg.connect(DSN) as db:
    try:
        with db.transaction():
            db.execute("UPDATE demo_accounts SET balance = balance + 500 WHERE id = 2")
            db.execute("UPDATE demo_accounts SET balance = balance - 500 WHERE id = 1")   # violates CHECK
    except psycopg.errors.CheckViolation:
        print("transfer refused and rolled back")
    print("balances:", db.execute("SELECT balance FROM demo_accounts ORDER BY id").fetchall())


# --- Lost update vs row lock: two workers each withdraw 60 from 100 ---
def withdraw(lock: bool, barrier: threading.Barrier, results: list):
    with psycopg.connect(DSN) as db, db.transaction():
        if not lock:
            balance = db.execute("SELECT balance FROM demo_accounts WHERE id = 1").fetchone()[0]
            barrier.wait()                       # both have read the old value
        else:
            barrier.wait()
            balance = db.execute("SELECT balance FROM demo_accounts WHERE id = 1 FOR UPDATE").fetchone()[0]
        if balance >= 60:
            db.execute("UPDATE demo_accounts SET balance = %s WHERE id = 1", (balance - 60,))
            results.append("paid")
        else:
            results.append("refused")


for lock in (False, True):
    with psycopg.connect(DSN, autocommit=True) as db:
        db.execute("UPDATE demo_accounts SET balance = 100 WHERE id = 1")
    barrier, results = threading.Barrier(2), []
    workers = [threading.Thread(target=withdraw, args=(lock, barrier, results)) for _ in range(2)]
    [w.start() for w in workers]
    [w.join() for w in workers]
    with psycopg.connect(DSN) as db:
        final = db.execute("SELECT balance FROM demo_accounts WHERE id = 1").fetchone()[0]
    print(f"FOR UPDATE={lock}: results={sorted(results)} final={final}")
