# 23. Mock interviews, behavioural questions, revision sheets

[Index](../README.md) · Previous: [22 Project 3](22-project-cloud-agent.md)

**All questions here are practice questions written for these notes.** They are not any company's real questions. Round types are based on public preparation guides listed in [SOURCES.md](../SOURCES.md). Those are prep sites, not first-hand reports, and each company differs. Ask the recruiter for the format.

## 1. How to practise

```mermaid
flowchart LR
    P[Pick a mock] --> T[Set a timer] --> S[Speak aloud<br/>and record] --> R[Score with the rubric] --> W[Write 3 weak points] --> F[Re-study that chapter] --> N[Repeat in 3 days] --> P
```

| Round you may meet | Tests | Practise with |
|---|---|---|
| Recruiter screen | Motivation, basics | Section 7 |
| Coding | Practical programming | Mock 1 |
| System design | AI architecture | Mock 2, [chapter 19](19-ai-system-design.md) |
| Problem breakdown | Vague problem to plan | Mock 3 |
| Customer role-play | Listening, pushback | Mock 4, [chapter 18](18-customer-discovery.md) |
| Technical depth | LLM, RAG, security | Mock 5 |
| Project deep dive | Did you really build it? | Mock 6 |
| Behavioural | How you work | Section 7 |

## 2. Mock 1: Coding (45 minutes)

Solve each in order. Talk while you type. State edge cases **before** coding.

1. Retry a flaky HTTP call. Back off. Do not retry client errors.
2. Limit each user to N requests in any window of W seconds.
3. Get a JSON ticket out of a model reply and validate it.
4. SQL: latest order and total spent per customer.

File: [`code/ch23/coding_mock.py`](../code/ch23/coding_mock.py)

```python
"""Four coding exercises with solutions and tests. Cover the solution, solve, then compare.
Run: python coding_mock.py
"""
import json
import random
import sqlite3
from collections import defaultdict, deque


# 1. Retry a flaky call with exponential backoff and jitter. Do not retry client errors.
class HttpError(Exception):
    def __init__(self, status: int):
        super().__init__(status)
        self.status = status


def with_retry(call, attempts=4, base=0.5, sleep=lambda s: None):
    for n in range(attempts):
        try:
            return call()
        except HttpError as err:
            if err.status not in (429, 500, 502, 503, 504) or n == attempts - 1:
                raise
            sleep(random.uniform(0, base * 2 ** n))      # "full jitter"


# 2. Allow at most `limit` requests per user in any `window` seconds (sliding window).
class RateLimiter:
    def __init__(self, limit: int, window: float):
        self.limit, self.window = limit, window
        self.hits: dict[str, deque] = defaultdict(deque)

    def allow(self, user: str, now: float) -> bool:
        q = self.hits[user]
        while q and now - q[0] >= self.window:
            q.popleft()
        if len(q) >= self.limit:
            return False
        q.append(now)
        return True


# 3. Get a JSON object out of a model reply and check it. Return None if it cannot be trusted.
def parse_ticket(reply: str) -> dict | None:
    start = reply.find("{")
    if start < 0:
        return None
    try:
        data, _ = json.JSONDecoder().raw_decode(reply[start:])   # handles nested braces
    except json.JSONDecodeError:
        return None
    if data.get("priority") not in ("low", "medium", "high"):
        return None
    if not isinstance(data.get("summary"), str) or not data["summary"].strip():
        return None
    return {"priority": data["priority"], "summary": data["summary"].strip()}


# 4. SQL: for each customer, the latest order and the total spent.
LATEST_SQL = """
SELECT customer, order_id, amount, total FROM (
  SELECT customer, id AS order_id, amount,
         SUM(amount) OVER (PARTITION BY customer) AS total,
         ROW_NUMBER() OVER (PARTITION BY customer ORDER BY created_at DESC, id DESC) AS rn
  FROM orders
) ranked WHERE rn = 1 ORDER BY customer
"""


if __name__ == "__main__":
    outcomes = iter([HttpError(503), HttpError(429), "ok"])

    def flaky():
        value = next(outcomes)
        if isinstance(value, Exception):
            raise value
        return value

    assert with_retry(flaky) == "ok"

    calls = []

    def bad_request():
        calls.append(1)
        raise HttpError(400)

    try:
        with_retry(bad_request)
    except HttpError:
        pass
    assert len(calls) == 1
    print("1 retry: ok")

    limiter = RateLimiter(limit=2, window=10)
    assert [limiter.allow("a", t) for t in (0, 1, 2, 10, 10.5)] == [True, True, False, True, False]
    assert limiter.allow("b", 2)
    print("2 rate limiter: ok")

    assert parse_ticket('Sure! {"priority": "high", "summary": " VPN down "} Bye') == \
        {"priority": "high", "summary": "VPN down"}
    assert parse_ticket('{"priority": "urgent", "summary": "x"}') is None
    assert parse_ticket("no json here") is None
    assert parse_ticket('{"priority": "low", "summary": ') is None
    print("3 parse model output: ok")

    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE orders (id INTEGER, customer TEXT, amount INTEGER, created_at TEXT)")
    db.executemany("INSERT INTO orders VALUES (?,?,?,?)",
                   [(1, "asha", 100, "2026-01-01"), (2, "asha", 250, "2026-03-01"), (3, "ravi", 75, "2026-02-01")])
    rows = db.execute(LATEST_SQL).fetchall()
    assert rows == [("asha", 2, 250, 350), ("ravi", 3, 75, 75)]
    print("4 SQL window functions: ok", rows)
```

**Real output** (`code/ch23/coding_mock.out`):

```text
1 retry: ok
2 rate limiter: ok
3 parse model output: ok
4 SQL window functions: ok [('asha', 2, 250, 350), ('ravi', 3, 75, 75)]
```

**Follow-ups to prepare**

| Follow-up | Answer |
|---|---|
| Why jitter? | So many clients do not retry at the same moment. |
| What if the call is a payment? | Retry only with an idempotency key. |
| Server sends `Retry-After`? | Respect it. |
| Rate limiter on 5 replicas? | Shared store such as Redis, with an atomic script, or limit at the gateway. |
| Memory growth in the limiter? | Remove users with empty queues. |
| Better than parsing text for JSON? | Use structured output with a schema, and still validate. |
| Speed up the SQL? | Index on `(customer, created_at DESC, id DESC)`; read the plan. |

Extra drills: merge overlapping time ranges; count tokens per user from a log file; write a chunker with overlap; walk a nested JSON; paginate an API until the last page. Also practise basic data-structure problems (arrays, hash maps, strings, trees) in **Python**, because some companies use classic coding rounds.

## 3. Mock 2: System design (45 minutes)

**Prompt:** "A hospital group wants an assistant that helps nurses find procedures from their documents."

| Minute | You do | Say something like |
|---|---|---|
| 0–8 | Clarify | "Who asks, on which device, in which situation? Is this for looking up a procedure, or for advice about a patient?" |
| 8–12 | Set scope | "Lookup of approved procedures only. No diagnosis or dosing advice. Do you agree?" |
| 12–16 | Numbers | "Assume 800 nurses, 10 questions per shift..." |
| 16–28 | Design | Ingestion with versions and approval status; hybrid search with department filter; answer shows the **exact** passage and version |
| 28–36 | Hardest part | "An old version of a procedure is the dangerous failure. Only the approved current version is indexed; retirement removes it at once." |
| 36–40 | Evaluation | Clinicians label a question set; zero tolerance for wrong-version answers |
| 40–43 | Failure | "If the model is down, show search results with documents." |
| 43–45 | Rollout | One ward, read-only, feedback, review weekly |

**Strong signals:** you noticed the safety risk without being asked; you offered **showing the source text** rather than rewriting it; you said who must approve (clinical and compliance teams).

**Weak signals:** starting with a model name; a multi-agent design; no evaluation.

## 4. Mock 3: Problem breakdown (30 minutes)

**Prompt:** "Our claims processing is too slow. Use AI."

**Worked conversation**

> **You:** Before AI, may I understand the flow? What happens from the moment a claim arrives until payment?
> **Interviewer:** Email with documents, a clerk types it in, an assessor reviews, finance pays.
> **You:** Where does a claim wait longest?
> **Interviewer:** We are not sure. Maybe data entry.
> **You:** Then my first step is to measure. Can we get timestamps for 100 recent claims? If claims wait 5 days for an assessor and data entry takes 10 minutes, automating entry will not help much.
> **Interviewer:** Assume entry and missing documents are the problem.
> **You:** Then two small pieces. First, check for missing documents on arrival and tell the sender at once. That is mostly rules plus document classification. Second, extract fields for the clerk to confirm. Which one hurts more?

**Framework:** goal → current flow → where is the delay or error → how do we know → smallest useful piece → measure → expand.

| Break it into | Question |
|---|---|
| Users | Who does the step today? |
| Data | What arrives, in what formats, how clean? |
| Decision | Which decisions need judgement, which follow rules? |
| Risk | What does a mistake cost, and who finds it? |
| Integration | Which systems must read or write? |
| Success | Which number moves? |

## 5. Mock 4: Customer role-play (20 minutes)

Ask a friend to read the customer lines and to be difficult.

### Scene A: "It gave a wrong answer in front of my boss"

> **Customer:** Your tool told my director we have 30 days of leave. We have 18. This is useless.
> **You:** I understand, that is a serious problem in that room. I would like to find out exactly what happened. Can you send me the question and the time?
> **Customer:** Can you promise it will never happen again?
> **You:** I cannot honestly promise a model is never wrong. What I can do: find the cause today, add this question to our tests so we catch it before any release, and make the answer show its source so staff can check. I will update you tomorrow by 5 pm.

Pattern: **acknowledge → get facts → no false promise → concrete action → time.**

### Scene B: "Just connect it to the production database"

> **Customer:** We do not have time for APIs. Give it the database password.
> **You:** I want to hit your date too. With direct access, a wrong or manipulated query could read or change anything. A read-only view with only the needed columns takes less work than a full API. Can your database team make one this week?

Pattern: **agree on the goal → state the risk in their terms → offer a faster safe path.**

### Scene C: "Your competitor says 99% accuracy"

> **You:** I do not know how they measured it. Accuracy depends on the questions and documents. I suggest we both run on the same 100 questions from your team, scored by your people.

### Scene D: a request you cannot answer

> **Customer:** Will this be compliant with our regulator?
> **You:** I should not guess on that. I can describe exactly where data goes and what is stored, and your compliance team can decide. Who should I send it to?

## 6. Mock 5: Technical depth (rapid fire, 60 seconds each)

| # | Question | Model answer in short |
|---|---|---|
| 1 | What is a token? | A piece of text the model reads and writes; you pay and are limited by tokens. |
| 2 | Context window? | The most the model can handle in one call, input plus output. |
| 3 | Does temperature 0 make output fully repeatable? | No. It reduces variation. |
| 4 | RAG or fine-tuning? | RAG for facts that change and need citations; fine-tuning for style or a fixed task format. |
| 5 | Bad answers in RAG: first check? | Was the right chunk retrieved? |
| 6 | Why hybrid search? | Vectors find meaning; keywords find exact codes and names. |
| 7 | What is reranking? | A stronger, slower model reorders the top results. |
| 8 | Who executes a tool call? | Your code. The model only asks. |
| 9 | Workflow or agent? | Workflow if steps are known; agent if they cannot be known in advance. |
| 10 | What is MCP? | An open protocol to connect AI apps to tools and data in a standard way. |
| 11 | How do you stop prompt injection? | You cannot fully. Limit what a successful injection can do. |
| 12 | Where do permissions go in RAG? | In the retrieval query, before the model sees text. |
| 13 | How do you evaluate? | Labelled set, code checks first, judges only after checking them against humans. |
| 14 | What is p95 latency? | 95% of requests are at or below this time. |
| 15 | Cut cost? | Measure, shorten context and output, cache safely, route to smaller models, re-evaluate. |
| 16 | Managed identity? | An identity the cloud gives your app, so no secret is stored. |
| 17 | Authentication vs authorization? | Who you are vs what you may do. |
| 18 | 401 vs 403? | Not authenticated vs not permitted. |
| 19 | What does an index cost? | Space and slower writes. |
| 20 | Image vs container? | Template vs running instance. |
| 21 | Why did my container exit? | Check `docker logs`, exit code, command, environment, memory. |
| 22 | Idempotency? | Doing it twice has the same effect as once. |
| 23 | Region vs availability zone? | Geographic area vs separate data centre groups inside it. |
| 24 | NSG vs firewall? | NSG filters by address and port at subnet or NIC; a firewall is a central service with richer rules. |
| 25 | When serverless? | Spiky or event-driven short work; watch limits and cold starts. |
| 26 | L4 vs L7 load balancer? | Connections by address and port vs HTTP-aware routing. |
| 27 | `async` helps with what? | Waiting on I/O, not heavy computation. |
| 28 | Pydantic's job? | Validate and convert data at the boundary. |
| 29 | Rate limit vs quota? | Speed of requests vs total allowed in a period. |
| 30 | Guardrails enough for safety? | No. One layer. Identity, least privilege, approval and audit matter more. |

## 7. Behavioural questions

### The STAR frame

| Letter | Say | Share of time |
|---|---|---|
| **S**ituation | Where and when | 15% |
| **T**ask | Your job in it | 10% |
| **A**ction | What **you** did, and why | 55% |
| **R**esult | What changed, and what you learned | 20% |

### "Tell me about yourself" (fill in your own true facts)

> "I am a [your role or degree]. I have worked mainly with [languages and tools]. I built [one project], where [one decision you made]. I want to be a forward deployed engineer because I like taking a real problem to working software, and I am now building [name only what you have finished]."

Check every sentence is true on the day. Say "learning" for what you are learning.

### "Why FDE?" (change to your own words)

> "I enjoy the whole path: understanding the problem, building, and seeing someone use it. My strength is [yours], and I want to use it where AI pilots often get stuck: on the way to production."

### Story bank

Fill this with **your real events**. Do not borrow stories.

| Theme | Your S, T, A, R (write it) |
|---|---|
| Hardest technical problem | ______ |
| A design decision and its trade-off | ______ |
| Handling failure of an external service | ______ |
| Security mindset | ______ |
| A mistake you made | ______ |
| Disagreement with a teammate | ______ |
| Learning something fast | ______ |
| Working under a deadline | ______ |
| Explaining something technical to a non-technical person | ______ |
| Feedback that changed you | ______ |

**Work stories:** never share client names, client data, internal designs or screenshots. Describe at a general level.

### Answer shapes for hard questions

| Question | Shape |
|---|---|
| "You have under a year of experience. Why you?" | Agree. Show proof: projects you can explain, security certificates, how fast you learned Python, with a demo. |
| "Tell me about a customer you handled." | If you have not: "I have not led a customer conversation. The closest I have is ___. I have practised discovery like this: ___." |
| "Did you write this code or did AI?" | The truth: which parts you used AI for, how you checked them, and then explain any file they open. |
| "A weakness?" | A real one, plus what you are doing about it. |
| "Where do you see yourself?" | Owning customer deployments end to end. |

### Questions to ask them

- What does the first 90 days look like for this role?
- How much of the work is coding, and how much customer time?
- How does field work get back into the product?
- How much travel or on-site work?
- How do you support someone early in their career?

## 8. Mock 6: Project deep dive (30 minutes)

For each project you claim, answer without looking:

1. What problem, for whom?
2. Draw it.
3. Trace one request through the code, file by file.
4. Why this database, model and framework?
5. What did you measure? What were the numbers? How big was the test set?
6. What broke? How did you find it?
7. How would an attacker abuse it?
8. What changes at 100 times the load?
9. What did you **not** build?
10. What would you do differently?

Real stories from Projects 2 and 3 that you can tell **after you reproduce them yourself**: the gate that passed while the model invented a refund time; the model claiming "approved" while the database said pending.

## 9. Scoring rubric

| Area | 1 | 3 | 5 |
|---|---|---|---|
| Clarifying | Jumps to solution | Some questions | Goal, users, risk and success agreed |
| Structure | Wanders | Mostly ordered | States a plan and follows it |
| Technical correctness | Major errors | Minor gaps | Correct, with trade-offs |
| Practicality | Ideal-world design | Some limits | Smallest useful step, rollout, failure |
| Safety and honesty | Overclaims | Mentions risk | States limits and what is unknown |
| Communication | Jargon, long | Clear mostly | Simple, checks understanding |

Average 4 or more, with no area below 3: ready.

## 10. Revision sheets

Read these the day before. Each chapter has a longer sheet at its end.

### Python and FastAPI
- List (ordered, changeable), tuple (fixed), dict (key to value), set (unique).
- Never use a mutable default argument.
- `with` closes resources. Catch narrow exceptions; chain with `raise ... from`.
- `venv` or `uv` per project; pin dependencies.
- `async def` + `await` for I/O; do not block the event loop.
- FastAPI: path operation → Pydantic model → dependency (auth, database) → response model.
- 200, 201, 204, 400, 401, 403, 404, 409, 422, 429, 500, 503.
- Test with `TestClient` and pytest.

### SQL and PostgreSQL
- Logical order: FROM/JOIN → WHERE → GROUP BY → HAVING → SELECT → ORDER BY → LIMIT.
- INNER, LEFT, RIGHT, FULL, CROSS. A `WHERE` on the right table can turn LEFT into INNER.
- B-tree default; GIN for text search and JSON; HNSW for vectors.
- ACID. Default isolation: Read Committed.
- `EXPLAIN (ANALYZE, BUFFERS)`; `ANALYZE` runs the statement, so take care with writes.
- Parameters, never string building.

### Git, Linux, integrations
- branch → commit → push → pull request → review → merge.
- `revert` is safe on shared history; `reset` rewrites.
- `ls`, `grep`, `tail -f`, `ps`, `lsof -i`, `df -h`, `du -sh`, `chmod`, `curl -v`.
- Webhook: verify signature, answer fast, process later, ignore duplicates.
- OAuth: authorization code with PKCE for users; client credentials for services.
- 429: respect `Retry-After`; backoff with jitter.

### Docker
- Dockerfile → image → container; registry for push and pull.
- Copy dependency list first for caching; multi-stage; non-root.
- Volumes keep data. Containers on one network reach each other by service name.
- `-p host:container`. `localhost` inside a container is the container itself.

### Cloud and Azure
- Zones for high availability; regions for disaster recovery.
- RTO: how long to recover. RPO: how much data you may lose.
- Scale out before scale up for stateless apps.
- Entra ID, RBAC (who, what, scope), managed identity, Key Vault, private endpoints.
- VM / S3-like Blob / App Gateway / Load Balancer / Container Apps / Functions / API Management / Monitor.
- Shared responsibility: the cloud secures the platform; you secure data, identity and configuration.

### LLM and RAG
- Prompt: role, task, context, rules, output format, examples.
- Structured output: schema, then validate.
- RAG: ingest → chunk → embed → store; query → filter → retrieve → rerank → generate → cite.
- Metrics: hit@k, groundedness, correctness, correct refusal.
- Same embedding model for documents and queries.

### Agents and MCP
- Loop: model → tool request → code runs it → result → repeat; bound it.
- Narrow tools, typed arguments, identity from session.
- Approval for irreversible actions; idempotency for writes.
- MCP: host, client, server; tools, resources, prompts; stdio or Streamable HTTP.
- Treat third-party MCP servers as untrusted code.

### Evaluation, operations, security
- Offline evals before release; online monitoring after.
- Trace every step: model, tokens, latency, tools, errors. Mind private data in traces.
- Lethal combination: private data + untrusted content + a way to send data out.
- OWASP Top 10 for LLM applications and for agentic applications.
- Least privilege, filter in retrieval, escape output, rate limit, audit, kill switch.

### Foundry and Bedrock
- Foundry: project, model deployments, Agent Service, Agent Framework, evaluations, tracing, guardrails. Prompt Flow is legacy.
- Bedrock: models via Converse, Knowledge Bases, Guardrails, AgentCore (Runtime, Gateway, Memory, Identity, Observability).
- Choose where the customer's data and identity already are.

### Customer work
- Discover: problem, user, current process, data, constraints, success, owner.
- Say the success measure and the out-of-scope list aloud, and write them.
- Demo: their problem → working flow → a failure handled → limits → next step.
- Pushback: listen, restate, answer with evidence, offer options.

## 11. Last week and interview day

| Day | Do |
|---|---|
| -7 | Mock 1 and 5 |
| -6 | Mock 2 |
| -5 | Mock 6 on every project |
| -4 | Mock 3 and 4 |
| -3 | Behavioural, recorded |
| -2 | Revision sheets; run your demo from a clean machine or container |
| -1 | Light review; sleep |
| Day | Water, charger, demo ready **offline**, a backup screen recording |

**If you do not know:** "I have not used that. From what I know about ___, I would expect ___. I would check ___." Never invent.

## Key terms

| Term | Meaning |
|---|---|
| STAR | Situation, Task, Action, Result |
| Rubric | A scoring table |
| Decomposition | Breaking a vague problem into parts |
| Deep dive | Detailed questions on one project or part |
