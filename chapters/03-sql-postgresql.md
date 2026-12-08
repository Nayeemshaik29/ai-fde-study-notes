# 03. SQL and PostgreSQL

[Index](../README.md) · Previous: [02](02-fastapi.md) · Next: [04](04-git-linux-testing-integrations.md)

## 1. Why it matters for an FDE

Customer data lives in databases. Before any AI work you must answer: what tables exist, how clean are they, who may see which rows?

**Customer example (made up):** a retailer says the assistant "gives wrong order status". The model is fine. Your query joins `orders` to `shipments` and gets two rows for split shipments, and the code takes the first one. SQL skill finds this in ten minutes.

If you already use PostgreSQL, spend your time on **query plans, transactions and explaining trade-offs aloud**.

## 2. Concepts: simple words, then the term

| Simple words | Technical term |
|---|---|
| A sheet with fixed columns | **Table** (relation) |
| The unique ID of a row | **Primary key** |
| A pointer to a row in another table | **Foreign key** |
| Combining tables on matching values | **JOIN** |
| A sorted lookup structure, like a book index | **Index** (usually a **B-tree**) |
| All steps succeed or none | **Transaction** (**ACID**) |
| How the database will run your query | **Query plan** |
| Avoiding the same fact in two places | **Normalisation** |
| Old row versions kept so readers do not block writers | **MVCC** (multi-version concurrency control) |

**ACID:** Atomicity (all or nothing), Consistency (rules stay true), Isolation (concurrent transactions do not corrupt each other), Durability (committed data survives a crash).

## 3. Diagrams

**Architecture of a PostgreSQL query**

```mermaid
flowchart LR
    App -->|SQL over a connection| Pool[Connection pool]
    Pool --> BE[Backend process]
    BE --> PA[Parser] --> PL[Planner<br/>uses statistics] --> EX[Executor]
    EX --> SB[(Shared buffers<br/>cache)]
    SB --> DF[(Data and index files)]
    EX --> WAL[(Write-ahead log)]
    AV[Autovacuum] --> DF
```

**Schema used in the lab**

```mermaid
erDiagram
    CUSTOMERS ||--o{ TICKETS : raises
    AGENTS |o--o{ TICKETS : handles
    CUSTOMERS { bigint id PK
        text name
        text email UK }
    AGENTS { bigint id PK
        text name }
    TICKETS { bigint id PK
        bigint customer_id FK
        bigint agent_id FK
        text status
        int priority
        timestamptz created_at
        jsonb meta }
```

**Order in which a SELECT is logically processed**

```mermaid
flowchart LR
    F[FROM and JOIN] --> W[WHERE] --> G[GROUP BY] --> H[HAVING] --> S[SELECT and window functions] --> D[DISTINCT] --> O[ORDER BY] --> L[LIMIT]
```

This is why a `SELECT` alias cannot be used in `WHERE`.

## 4. Key components

| Component | What it does | When to use |
|---|---|---|
| `SELECT` | Read rows | Always name the columns you need |
| `INSERT` | Add rows | With `RETURNING` and `ON CONFLICT` |
| `UPDATE` | Change rows | Always with `WHERE` |
| `DELETE` | Remove rows | Consider soft delete or archive |
| `INNER JOIN` | Matching rows only | Required relationship |
| `LEFT JOIN` | All left rows, matches if any | Optional relationship |
| `FULL JOIN` | All rows of both | Reconciliation |
| `CROSS JOIN` | Every combination | Generating grids |
| `NOT EXISTS` | Rows without a match | "Customers with no orders" |
| CTE (`WITH`) | Named sub-query | Readability |
| Window function | Calculation across related rows without collapsing them | Top-N per group, running totals |
| B-tree index | Equality and ranges | Default |
| Composite index | Several columns | Filter + sort together |
| Partial index | Only some rows | Hot subset such as `status='open'` |
| GIN index | Inside values | `jsonb`, arrays, full-text search |
| HNSW / IVFFlat (pgvector) | Nearest neighbour search | Embeddings ([chapter 12](12-rag.md)) |
| `EXPLAIN ANALYZE` | Real plan and timings | Any slow query |
| `VACUUM` / `ANALYZE` | Clean dead rows / refresh statistics | Mostly automatic |
| Row-level security | Database filters rows per user | Multi-tenant data |

## 5. How to use it

### 5.1 Setup

```bash
docker run -d --name fdenotes-pg -e POSTGRES_PASSWORD=dev -e POSTGRES_DB=notes -p 127.0.0.1:5499:5432 pgvector/pgvector:pg17
```

```bash
docker exec -i fdenotes-pg psql -U postgres -d notes -v ON_ERROR_STOP=1 < code/ch03/lab.sql
```

### 5.2 The lab: CRUD, joins, transactions, indexes, plans, security

File: [`code/ch03/lab.sql`](../code/ch03/lab.sql)

```sql
-- SQL lab for PostgreSQL. Safe to run again: it recreates its own schema.
-- docker exec -i fdenotes-pg psql -U postgres -d notes -v ON_ERROR_STOP=1 < code/ch03/lab.sql
\pset pager off
DROP SCHEMA IF EXISTS lab CASCADE;
CREATE SCHEMA lab;
SET search_path TO lab;

\echo '=== 1. Schema design ==='
CREATE TABLE customers (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        text        NOT NULL,
    email       text        NOT NULL UNIQUE,
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE agents (
    id    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name  text NOT NULL
);
CREATE TABLE tickets (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  bigint      NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    agent_id     bigint      REFERENCES agents(id),
    title        text        NOT NULL,
    status       text        NOT NULL DEFAULT 'open' CHECK (status IN ('open','pending','closed')),
    priority     int         NOT NULL DEFAULT 3 CHECK (priority BETWEEN 1 AND 5),
    created_at   timestamptz NOT NULL DEFAULT now(),
    meta         jsonb       NOT NULL DEFAULT '{}'
);

\echo '=== 2. INSERT ==='
INSERT INTO customers (name, email) VALUES
    ('Acme Bank', 'ops@acme.example'),
    ('Globex',    'it@globex.example'),
    ('Initech',   'help@initech.example');
INSERT INTO agents (name) VALUES ('Asha'), ('Ravi'), ('Meera');
INSERT INTO tickets (customer_id, agent_id, title, status, priority) VALUES
    (1, 1, 'Login fails',      'open',    1),
    (1, 2, 'Report is slow',   'pending', 3),
    (2, 1, 'VPN drops',        'closed',  2),
    (2, NULL, 'New laptop',    'open',    4);
-- RETURNING gives back generated values without a second query
INSERT INTO tickets (customer_id, title) VALUES (1, 'Password reset') RETURNING id, status, priority;
-- Upsert: insert, or update when the unique key already exists
INSERT INTO customers (name, email) VALUES ('Acme Bank Ltd', 'ops@acme.example')
ON CONFLICT (email) DO UPDATE SET name = EXCLUDED.name
RETURNING id, name;

\echo '=== 3. SELECT: filter, sort, page, aggregate ==='
SELECT id, title, priority FROM tickets
WHERE status = 'open' AND priority <= 4
ORDER BY priority, id
LIMIT 10;
SELECT status, count(*) AS total, round(avg(priority), 2) AS avg_priority
FROM tickets
GROUP BY status
HAVING count(*) >= 1
ORDER BY total DESC, status;

\echo '=== 4. JOINs ==='
\echo '-- INNER: only tickets that have an agent'
SELECT t.id, t.title, a.name FROM tickets t JOIN agents a ON a.id = t.agent_id ORDER BY t.id;
\echo '-- LEFT: every ticket, agent may be NULL'
SELECT t.id, t.title, coalesce(a.name, 'unassigned') AS agent
FROM tickets t LEFT JOIN agents a ON a.id = t.agent_id ORDER BY t.id;
\echo '-- Anti-join: customers with no tickets'
SELECT c.name FROM customers c
WHERE NOT EXISTS (SELECT 1 FROM tickets t WHERE t.customer_id = c.id);
\echo '-- FULL: unmatched rows from both sides'
SELECT a.name AS agent, t.title FROM agents a FULL JOIN tickets t ON t.agent_id = a.id
WHERE a.id IS NULL OR t.id IS NULL ORDER BY 1 NULLS LAST;
\echo '-- CROSS: every combination'
SELECT count(*) AS combinations FROM agents CROSS JOIN customers;

\echo '=== 5. CTE and window function ==='
WITH ranked AS (
    SELECT c.name, t.title, t.priority,
           row_number() OVER (PARTITION BY c.id ORDER BY t.priority, t.id) AS rn
    FROM customers c JOIN tickets t ON t.customer_id = c.id
)
SELECT name, title, priority FROM ranked WHERE rn = 1 ORDER BY name;

\echo '=== 6. UPDATE and DELETE (always with WHERE) ==='
UPDATE tickets SET status = 'pending', agent_id = 3 WHERE id = 4 RETURNING id, status, agent_id;
DELETE FROM tickets WHERE status = 'closed' RETURNING id, title;

\echo '=== 7. NULL is not a value ==='
SELECT NULL = NULL AS eq, NULL IS NULL AS is_null,
       count(*) AS all_rows, count(agent_id) AS rows_with_agent FROM tickets;

\echo '=== 8. Transactions ==='
BEGIN;
UPDATE tickets SET priority = 5;
SELECT min(priority) AS inside_tx FROM tickets;
ROLLBACK;
SELECT min(priority) AS after_rollback FROM tickets;
BEGIN;
UPDATE tickets SET priority = 2 WHERE id = 2;
SAVEPOINT before_risky;
DELETE FROM tickets;
ROLLBACK TO SAVEPOINT before_risky;
COMMIT;
SELECT count(*) AS rows_left, (SELECT priority FROM tickets WHERE id = 2) AS ticket2 FROM tickets;

\echo '=== 9. Indexes and query plans ==='
INSERT INTO tickets (customer_id, title, status, priority, created_at, meta)
SELECT 1 + (g % 3), 'bulk ' || g,
       CASE WHEN g % 100 = 0 THEN 'open' ELSE 'closed' END,
       1 + (g % 5), now() - (g || ' minutes')::interval,
       jsonb_build_object('channel', CASE WHEN g % 500 = 0 THEN 'phone' ELSE 'email' END)
FROM generate_series(1, 200000) AS g;
ANALYZE tickets;
\echo '-- before index'
EXPLAIN (ANALYZE, BUFFERS, COSTS ON)
SELECT id, title FROM tickets WHERE status = 'open' ORDER BY created_at DESC LIMIT 20;
CREATE INDEX idx_tickets_open_recent ON tickets (created_at DESC) WHERE status = 'open';   -- partial index
ANALYZE tickets;
\echo '-- after partial index'
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, title FROM tickets WHERE status = 'open' ORDER BY created_at DESC LIMIT 20;
\echo '-- composite index: column order matters'
CREATE INDEX idx_tickets_customer_created ON tickets (customer_id, created_at DESC);
EXPLAIN SELECT * FROM tickets WHERE customer_id = 2 ORDER BY created_at DESC LIMIT 5;
\echo '-- a function on the column hides it from a plain index'
CREATE INDEX idx_tickets_title ON tickets (title);
ANALYZE tickets;
EXPLAIN SELECT id FROM tickets WHERE title = 'bulk 500';
EXPLAIN SELECT id FROM tickets WHERE lower(title) = 'bulk 500';
\echo '-- JSONB with a GIN index'
CREATE INDEX idx_tickets_meta ON tickets USING gin (meta);
ANALYZE tickets;
EXPLAIN SELECT count(*) FROM tickets WHERE meta @> '{"channel":"phone"}';

\echo '=== 10. Row-level security: the database enforces tenant isolation ==='
ALTER TABLE tickets ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_only ON tickets
    USING (customer_id = current_setting('app.customer_id')::bigint);
DROP ROLE IF EXISTS app_reader;
CREATE ROLE app_reader;
GRANT USAGE ON SCHEMA lab TO app_reader;
GRANT SELECT ON tickets TO app_reader;
BEGIN;
SET LOCAL ROLE app_reader;
SET LOCAL app.customer_id = '2';
SELECT DISTINCT customer_id FROM tickets;
COMMIT;
```

**Real output** (`code/ch03/lab.out`):

```text
Pager usage is off.
NOTICE:  schema "lab" does not exist, skipping
DROP SCHEMA
CREATE SCHEMA
SET
=== 1. Schema design ===
CREATE TABLE
CREATE TABLE
CREATE TABLE
=== 2. INSERT ===
INSERT 0 3
INSERT 0 3
INSERT 0 4
 id | status | priority 
----+--------+----------
  5 | open   |        3
(1 row)

INSERT 0 1
 id |     name      
----+---------------
  1 | Acme Bank Ltd
(1 row)

INSERT 0 1
=== 3. SELECT: filter, sort, page, aggregate ===
 id |     title      | priority 
----+----------------+----------
  1 | Login fails    |        1
  5 | Password reset |        3
  4 | New laptop     |        4
(3 rows)

 status  | total | avg_priority 
---------+-------+--------------
 open    |     3 |         2.67
 closed  |     1 |         2.00
 pending |     1 |         3.00
(3 rows)

=== 4. JOINs ===
-- INNER: only tickets that have an agent
 id |     title      | name 
----+----------------+------
  1 | Login fails    | Asha
  2 | Report is slow | Ravi
  3 | VPN drops      | Asha
(3 rows)

-- LEFT: every ticket, agent may be NULL
 id |     title      |   agent    
----+----------------+------------
  1 | Login fails    | Asha
  2 | Report is slow | Ravi
  3 | VPN drops      | Asha
  4 | New laptop     | unassigned
  5 | Password reset | unassigned
(5 rows)

-- Anti-join: customers with no tickets
  name   
---------
 Initech
(1 row)

-- FULL: unmatched rows from both sides
 agent |     title      
-------+----------------
 Meera | 
       | New laptop
       | Password reset
(3 rows)

-- CROSS: every combination
 combinations 
--------------
            9
(1 row)

=== 5. CTE and window function ===
     name      |    title    | priority 
---------------+-------------+----------
 Acme Bank Ltd | Login fails |        1
 Globex        | VPN drops   |        2
(2 rows)

=== 6. UPDATE and DELETE (always with WHERE) ===
 id | status  | agent_id 
----+---------+----------
  4 | pending |        3
(1 row)

UPDATE 1
 id |   title   
----+-----------
  3 | VPN drops
(1 row)

DELETE 1
=== 7. NULL is not a value ===
 eq | is_null | all_rows | rows_with_agent 
----+---------+----------+-----------------
    | t       |        4 |               3
(1 row)

=== 8. Transactions ===
BEGIN
UPDATE 4
 inside_tx 
-----------
         5
(1 row)

ROLLBACK
 after_rollback 
----------------
              1
(1 row)

BEGIN
UPDATE 1
SAVEPOINT
DELETE 4
ROLLBACK
COMMIT
 rows_left | ticket2 
-----------+---------
         4 |       2
(1 row)

=== 9. Indexes and query plans ===
INSERT 0 200000
ANALYZE
-- before index
                                                              QUERY PLAN                                                              
--------------------------------------------------------------------------------------------------------------------------------------
 Limit  (cost=5169.88..5172.18 rows=20 width=27) (actual time=10.091..12.900 rows=20 loops=1)
   Buffers: shared hit=2704
   ->  Gather Merge  (cost=5169.88..5309.26 rows=1212 width=27) (actual time=10.089..12.896 rows=20 loops=1)
         Workers Planned: 1
         Workers Launched: 1
         Buffers: shared hit=2704
         ->  Sort  (cost=4169.87..4172.90 rows=1212 width=27) (actual time=8.374..8.375 rows=20 loops=2)
               Sort Key: created_at DESC
               Sort Method: top-N heapsort  Memory: 26kB
               Buffers: shared hit=2704
               Worker 0:  Sort Method: top-N heapsort  Memory: 26kB
               ->  Parallel Seq Scan on tickets  (cost=0.00..4137.62 rows=1212 width=27) (actual time=0.011..8.139 rows=1001 loops=2)
                     Filter: (status = 'open'::text)
                     Rows Removed by Filter: 99001
                     Buffers: shared hit=2667
 Planning:
   Buffers: shared hit=34
 Planning Time: 0.112 ms
 Execution Time: 12.928 ms
(19 rows)

CREATE INDEX
ANALYZE
-- after partial index
                                                                 QUERY PLAN                                                                  
---------------------------------------------------------------------------------------------------------------------------------------------
 Limit  (cost=0.28..1.20 rows=20 width=27) (actual time=0.018..0.035 rows=20 loops=1)
   Buffers: shared hit=19 read=2
   ->  Index Scan using idx_tickets_open_recent on tickets  (cost=0.28..93.68 rows=2027 width=27) (actual time=0.017..0.032 rows=20 loops=1)
         Buffers: shared hit=19 read=2
 Planning:
   Buffers: shared hit=22 read=1
 Planning Time: 0.127 ms
 Execution Time: 0.043 ms
(8 rows)

-- composite index: column order matters
CREATE INDEX
                                                QUERY PLAN                                                 
-----------------------------------------------------------------------------------------------------------
 Limit  (cost=0.42..1.34 rows=5 width=77)
   ->  Index Scan using idx_tickets_customer_created on tickets  (cost=0.42..12244.44 rows=66448 width=77)
         Index Cond: (customer_id = 2)
(3 rows)

-- a function on the column hides it from a plain index
CREATE INDEX
ANALYZE
                                   QUERY PLAN                                    
---------------------------------------------------------------------------------
 Index Scan using idx_tickets_title on tickets  (cost=0.42..8.44 rows=1 width=8)
   Index Cond: (title = 'bulk 500'::text)
(2 rows)

                                QUERY PLAN                                 
---------------------------------------------------------------------------
 Gather  (cost=1000.00..5531.74 rows=1000 width=8)
   Workers Planned: 1
   ->  Parallel Seq Scan on tickets  (cost=0.00..4431.74 rows=588 width=8)
         Filter: (lower(title) = 'bulk 500'::text)
(4 rows)

-- JSONB with a GIN index
CREATE INDEX
ANALYZE
                                       QUERY PLAN                                        
-----------------------------------------------------------------------------------------
 Aggregate  (cost=1177.66..1177.67 rows=1 width=8)
   ->  Bitmap Heap Scan on tickets  (cost=126.31..1176.70 rows=387 width=0)
         Recheck Cond: (meta @> '{"channel": "phone"}'::jsonb)
         ->  Bitmap Index Scan on idx_tickets_meta  (cost=0.00..126.21 rows=387 width=0)
               Index Cond: (meta @> '{"channel": "phone"}'::jsonb)
(5 rows)

=== 10. Row-level security: the database enforces tenant isolation ===
ALTER TABLE
CREATE POLICY
NOTICE:  role "app_reader" does not exist, skipping
DROP ROLE
CREATE ROLE
GRANT
GRANT
BEGIN
SET
SET
 customer_id 
-------------
           2
(1 row)

COMMIT
```

### 5.3 How to read a query plan

Read from the **innermost** node outward.

| You see | It means | Think about |
|---|---|---|
| `Seq Scan` | Reads the whole table | Fine for small tables or most rows |
| `Index Scan` | Uses index, then fetches rows | Good for few rows |
| `Index Only Scan` | Answer comes from the index | Very good |
| `Bitmap Index/Heap Scan` | Collects matches, then reads pages in order | Medium selectivity |
| `Nested Loop` | For each outer row, look up inner | Good when outer is small |
| `Hash Join` | Build a hash table, probe it | Large unsorted sets |
| `Merge Join` | Merge two sorted inputs | Both already sorted |
| `Sort ... Disk` | Sort spilled to disk | Index or `work_mem` |
| `rows=10` but `actual rows=100000` | Bad estimate | `ANALYZE`, better statistics |
| `Rows Removed by Filter: 99001` | Wasted reading | Index candidate |

In the lab output, the partial index changed the query from a parallel sequential scan over 200,000 rows (about 13 ms on my machine) to an index scan touching 20 rows (under 0.1 ms). Your numbers will differ.

`EXPLAIN ANALYZE` **really runs** the query. Never use it on an `UPDATE` or `DELETE` in production without a transaction you roll back.

### 5.4 From Python: injection, transactions, locking

File: [`code/ch03/from_python.py`](../code/ch03/from_python.py)

```python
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
```

**Real output** (`code/ch03/from_python.out`):

```text
string formatting returned 2 rows; parameters returned 0
transfer refused and rolled back
balances: [(100,), (100,)]
FOR UPDATE=False: results=['paid', 'paid'] final=40
FOR UPDATE=True: results=['paid', 'refused'] final=40
```

Look at the two last lines. Without a lock, **both** withdrawals said "paid", but the balance only fell by 60. That is a **lost update**: money disappeared from the books. With `FOR UPDATE`, one worker waited and then correctly refused.

Three fixes: pessimistic lock (`FOR UPDATE`), optimistic lock (a `version` column), or one atomic statement:

```sql
UPDATE demo_accounts SET balance = balance - 60 WHERE id = 1 AND balance >= 60;
```

### 5.5 Isolation levels in PostgreSQL

| Level | Behaviour | Note |
|---|---|---|
| Read Committed (default) | Each statement sees data committed before it started | Lost updates possible with read-then-write |
| Repeatable Read | The whole transaction sees one snapshot | Conflicting writes fail; retry |
| Serializable | As if transactions ran one at a time | Retry on serialization errors |

PostgreSQL does not allow dirty reads at any level. Source: [PostgreSQL transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

### 5.6 Schema design steps

1. List the **things** (nouns) and their relationships.
2. One table per thing. Many-to-many needs a join table.
3. Pick keys. `bigint identity` is compact; UUIDs are safe to create outside the database.
4. Add constraints: `NOT NULL`, `UNIQUE`, `CHECK`, foreign keys. The database is the last guard.
5. Use `timestamptz`, `numeric` or integer minor units for money, `text` for strings.
6. Index for your **queries**, and index foreign keys you join or delete on (PostgreSQL does not do that automatically).
7. Change schemas with migrations (Flyway in Java, or Alembic in Python).

| Normal form | Short rule |
|---|---|
| 1NF | One value per cell |
| 2NF | Every column depends on the whole key |
| 3NF | No column depends on another non-key column |

Denormalise only for a measured read problem, and decide how the copy stays correct.

## 6. Java/Spring comparison

| Spring / JPA | Plain meaning here |
|---|---|
| `@Transactional` | `BEGIN ... COMMIT`; by default rolls back on unchecked exceptions only |
| `@Version` | Optimistic locking |
| `@Lock(PESSIMISTIC_WRITE)` | `SELECT ... FOR UPDATE` |
| Lazy loading + loop | The **N+1 problem**: 1 query for the list, then 1 per item |
| HikariCP | Connection pool (in Python: `psycopg_pool` or SQLAlchemy's pool) |
| Flyway | Common in Java; Python projects often use Alembic |
| `ddl-auto=update` | Never in production |

## 7. Common mistakes, debugging, trade-offs

| Mistake | Symptom | Fix |
|---|---|---|
| String-built SQL | Injection | Parameters |
| `SELECT *` | Slow, breaks on new columns | Name columns |
| `WHERE` on the right table of a `LEFT JOIN` | Silently becomes inner join | Put the condition in `ON` |
| `NOT IN` with NULLs | Returns nothing | `NOT EXISTS` |
| Function on indexed column | Index ignored | Expression index `ON t (lower(title))` |
| Large `OFFSET` | Slower on later pages | **Keyset pagination**: `WHERE id < $last` |
| Long open transaction | Locks held, table bloat | Keep transactions short; no LLM calls inside |
| Index everything | Slow writes, wasted disk | Index measured queries |
| Letting an LLM run raw SQL | Data loss or leaks | Read-only role, allow-listed views, timeouts, row limits ([chapter 15](15-ai-security.md)) |

**Debugging a slow database**

```sql
SELECT pid, now() - query_start AS running, wait_event_type, state, left(query, 80)
FROM pg_stat_activity WHERE state <> 'idle' ORDER BY running DESC;
```

Then `EXPLAIN (ANALYZE, BUFFERS)` the suspect. For history, the `pg_stat_statements` extension ranks queries by total time.

**Trade-offs**

| Choice | Gain | Cost |
|---|---|---|
| Index | Fast reads | Slower writes, storage |
| Normalised | One source of truth | More joins |
| `jsonb` | Flexible fields | Weaker constraints and statistics |
| pgvector in the same database | One system, SQL filters with vectors | A dedicated vector store may scale search further |
| Read replica | Offloads reads | Replication lag: users may not see their own write |

## 8. Interview questions

### Basic
**Q. `WHERE` vs `HAVING`?** `WHERE` filters rows before grouping. `HAVING` filters groups after.

**Q. `DELETE` vs `TRUNCATE` vs `DROP`?** Delete chosen rows; empty the whole table quickly; remove the table itself.

**Q. Primary key vs unique?** A primary key is unique and not null, one per table. You can have many unique constraints, and they allow NULLs.

### Medium
**Q. Why might an index not be used?** The query returns a large share of rows; the column is wrapped in a function or cast; the leading column of a composite index is not filtered; statistics are stale; the table is tiny.

**Q. Index on `(customer_id, created_at)`: which queries benefit?** Filters on `customer_id`, optionally with a range or sort on `created_at`. A filter on `created_at` alone benefits much less, if at all.

**Q. What is MVCC?** Updates write a new row version. Readers see the version visible to their snapshot, so reads do not block writes. Old versions are removed by vacuum.

**Q. What causes a deadlock?** Two transactions lock rows in opposite order. PostgreSQL aborts one. Lock in a consistent order and retry.

### Scenario
**Q. A query that took 50 ms now takes 20 s. Nothing was deployed.** Check data growth, stale statistics, bloat, a changed plan, lock waits, and a noisy neighbour. Look at `pg_stat_activity`, compare the plan, run `ANALYZE`, then fix the root cause.

**Q. Add a column to a huge live table.** Adding a nullable column or one with a constant default is quick in modern PostgreSQL. Build indexes with `CREATE INDEX CONCURRENTLY`. Backfill in small batches. Add constraints as `NOT VALID`, then validate.

**Q. The assistant must answer "show my invoices" for many companies in one database.** Never trust the model to add the filter. Take the tenant from the verified token, apply it in code with parameters, and enforce it again with row-level security. The model never sees other tenants' rows.

## 9. Hands-on task

1. Add a `ticket_events` table (history of status changes) with a foreign key.
2. Write a query: for each agent, average hours from open to close, using window functions or aggregates.
3. Make one query slow, read its plan, add one index, compare.
4. Create the lost update yourself in two `psql` windows, then fix it with a version column.

## Revision sheet

- Logical order: FROM → WHERE → GROUP BY → HAVING → SELECT → ORDER BY → LIMIT.
- JOINs: inner, left, right, full, cross; anti-join with `NOT EXISTS`.
- `NULL = NULL` is unknown; use `IS NULL`.
- Upsert: `ON CONFLICT ... DO UPDATE`.
- ACID; Read Committed default; `FOR UPDATE`; version column.
- Indexes: B-tree, composite (order!), partial, expression, GIN, HNSW.
- `EXPLAIN (ANALYZE, BUFFERS)`: scans, joins, estimates vs actual.
- Parameters always. Least-privilege database role.

## Key terms

| Term | Meaning |
|---|---|
| DDL / DML | Statements that define structure / change data |
| Selectivity | Fraction of rows a condition keeps |
| Cardinality | Number of distinct values or rows |
| WAL | Log written before data files; used for recovery and replication |
| Bloat | Space taken by dead row versions |
| N+1 | One query per item after a list query |
| Connection pool | Reused open connections |
