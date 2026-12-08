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
