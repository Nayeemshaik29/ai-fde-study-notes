# 19. AI system design case studies

[Index](../README.md) · Previous: [18](18-customer-discovery.md) · Next: [20 Project 1](20-project-knowledge-assistant.md)

These are **practice cases written for these notes**, not any company's real interview questions. All volumes and prices are **assumptions** to practise estimation.

## 1. Why it matters for an FDE

In the design round and in real meetings you must turn a goal into boxes, numbers, risks and a plan in 45–60 minutes.

**Customer example (made up):** "Can your assistant serve 5,000 employees?" You need a rough number of requests per second, tokens per day, and the model quota, within two minutes.

## 2. Concepts: simple words, then the term

| Simple words | Term |
|---|---|
| What it must do | **Functional requirements** |
| How well: speed, uptime, safety, cost | **Non-functional requirements** |
| Rough arithmetic | **Back-of-envelope estimation** |
| Choosing and giving something up | **Trade-off** |
| Still useful when a part fails | **Graceful degradation** |

## 3. The method

```mermaid
flowchart LR
    A[1 Clarify<br/>users, tasks, success, risk] --> B[2 Requirements<br/>functional + non-functional]
    B --> C[3 Estimate<br/>load, tokens, storage, cost]
    C --> D[4 High-level design]
    D --> E[5 Deep dive<br/>the hardest part]
    E --> F[6 Evaluation]
    F --> G[7 Security and failure]
    G --> H[8 Rollout and trade-offs]
```

**Generic reference architecture**

```mermaid
flowchart TB
    U[Channels: web, chat, email, voice] --> GW[Gateway: auth, limits]
    GW --> ORC[Orchestrator<br/>router, workflow or agent]
    ORC --> RET[Retrieval service] --> IDX[(Search index)]
    ORC --> MG[Model gateway<br/>routing, quota, fallback, cache] --> M1[Model A] & M2[Model B]
    ORC --> TOOLS[Tool services] --> SOR[(Systems of record)]
    ORC --> ST[(State and history)]
    ING[Ingestion pipeline] --> IDX
    SRC[(Sources)] --> ING
    ORC -.-> OBS[(Traces, metrics, audit)]
    OBS -.-> EVAL[Evaluation]
```

## 4. Key components

| Component | Does | Include when |
|---|---|---|
| Gateway | Auth, rate limit | Always |
| Orchestrator | Controls steps | Always |
| Retrieval | Finds knowledge | Private or changing facts |
| Model gateway | One place for models, quota, fallback, cost | More than one app or model |
| Tool services | Safe actions | The system must act |
| Queue and workers | Slow or bulk work | Anything over a few seconds in bulk |
| Human review | Approval or correction | Costly errors |
| Observability and evals | Know it works | Always |

## 5. How to use it: estimation, with a worked example

**Assumptions:** 5,000 employees; 30% use it daily; 4 questions each; 8 working hours; peak is 5× average. Each question: 3,000 input tokens (instructions + chunks), 300 output.

| Quantity | Arithmetic | Result |
|---|---|---|
| Questions per day | 5,000 × 0.30 × 4 | 6,000 |
| Average per second | 6,000 / 28,800 s | 0.21 |
| Peak per second | × 5 | about 1 |
| Peak tokens per minute | 1 × 60 × 3,300 | about 198,000 |
| Input tokens per day | 6,000 × 3,000 | 18 million |
| Output tokens per day | 6,000 × 300 | 1.8 million |
| Cost per day at **assumed** $0.50 and $1.50 per million | 18×0.50 + 1.8×1.50 | $11.70 |
| In flight at 5 s latency | 1 × 5 | about 5 |

What it tells you: compute is tiny; the **model's tokens-per-minute quota** is the limit to check; cost is modest at these prices, and 10× at a model 10× the price.

**Storage example:** 20,000 documents × 20 chunks = 400,000 chunks. At 768 dimensions × 4 bytes ≈ 3 KB per vector → about 1.2 GB of raw vectors, plus index and text. This fits comfortably in PostgreSQL with pgvector.

## 6. Case studies

### Case 1: Company knowledge assistant

**Ask:** "Employees waste time finding policies."

**Clarify:** which sources, permissions, languages, expected questions, what is success.

**Design:** the reference architecture without write tools. Ingestion from SharePoint/wiki with ACLs → hybrid search with permission filter → rerank → cited answer or "I don't know" → feedback button.

**Deep dive: permissions.** Sync group membership; filter in the query; test with a user who should see nothing; handle revocation delay (state the maximum).

**Evaluate:** hit@5, groundedness, correct refusal, permission leak = 0 on the test set.

**Failure:** model down → show top passages with links (still useful).

**Trade-off:** managed search (fast to ship, less control) vs pgvector (control, more work). Built in [chapter 20](20-project-knowledge-assistant.md).

### Case 2: Customer support agent

**Ask:** "Reduce ticket load for order questions and returns."

```mermaid
flowchart LR
    C[Customer] --> R{Router}
    R -->|policy question| RAG[RAG answer]
    R -->|order status| T1[Read tool]
    R -->|refund| T2[Propose refund] --> H[Human or rule approval] --> T3[Refund API]
    R -->|angry, legal, unknown| HU[Human agent with summary]
```

**Deep dive: safe actions.** Identity from the login, not the chat text; rules in code; idempotency key per refund; amount limits; audit.

**Evaluate:** resolution rate, **wrong-action rate** (target zero), escalation quality, customer feedback, cost per resolved ticket. Do not count "customer gave up" as resolved.

**Rollout:** agent-assist first, then self-service for status, then limited refunds. Built in [chapter 21](21-project-support-agent.md).

### Case 3: Document extraction at volume (invoices)

**Assume:** 10,000 invoices per day, various layouts, into the ERP.

```mermaid
flowchart LR
    IN[Email / upload] --> BL[(Blob)] --> Q[(Queue)]
    Q --> W[Workers: OCR + layout] --> X[LLM extraction<br/>to JSON schema]
    X --> V{Validation rules:<br/>totals add up, vendor known,<br/>not a duplicate}
    V -->|pass, high confidence| ERP[(ERP)]
    V -->|fail| REV[Human review UI] --> ERP
    REV --> GOLD[(Corrections → eval set)]
```

**Key points:** this is **asynchronous**, not chat. 10,000/day ≈ 0.12/s average; a queue absorbs month-end peaks. Use code checks (line items sum to total) rather than asking the model if it is sure. Model self-reported confidence is weak; combine with rules and OCR confidence. Security: invoice text is untrusted (a "pay to this new account" note must never change vendor bank details).

**Evaluate:** field-level precision and recall, straight-through rate, error rate among auto-posted.

### Case 4: Natural-language analytics ("ask your data")

**Ask:** "Managers want to ask questions about sales."

**Design:** a **semantic layer** (approved views with described columns and metric definitions) → the model writes a query over those views only → parser checks it is a single read-only statement → run with the user's row-level security, timeout and row limit → show result **and the query** → chart.

**Deep dive: correctness.** The dangerous failure is a plausible wrong number. Controls: defined metrics ("revenue" means exactly one thing), example question–query pairs, evaluation by comparing result sets, and showing assumptions ("excluding returns").

**Alternative:** fixed parameterised reports exposed as tools for the common 20 questions. Safer, less flexible.

### Case 5: Security operations triage assistant 

**Ask:** "Analysts drown in alerts in Microsoft Sentinel."

```mermaid
flowchart LR
    S[Sentinel incident] --> A[Automation rule / playbook] --> AG[Triage agent]
    AG -->|read-only| K[KQL query templates]
    AG -->|read-only| TI[Threat intel, asset, user info]
    AG --> R[Summary: what happened, evidence,<br/>suggested severity and next steps]
    R --> AN[Analyst decides]
    AN --> ACT[Response playbooks with approval]
```

**Deep dive: log text is attacker-controlled.** A user-agent string or email subject can carry instructions. So: the agent has no response actions, uses **parameterised KQL templates** (not free-form queries), and every claim links to the query result.

**Evaluate:** on past, closed incidents: agreement with analyst verdict, **missed true positives** (most important), time to triage.

**Note:** Microsoft sells AI features for security operations (Security Copilot). A good FDE asks first whether the built-in product already meets the need.

Use this case in interviews: it shows depth others lack. Say clearly it is a design you studied, unless you build it.

### Case 6: Multi-tenant AI platform for many customers

**Ask:** "One assistant product, 200 client companies."

| Concern | Choice |
|---|---|
| Data isolation | Tenant ID on every row and chunk + row-level security; separate index or database for the strictest clients |
| Noisy neighbour | Per-tenant rate limits and token budgets |
| Configuration | Per-tenant prompts, sources, tools, guardrails, as versioned config |
| Cost | Usage metering per tenant |
| Evaluation | Shared core set plus per-tenant sets |
| Release | Canary by tenant; feature flags |
| Deletion | A tested "remove this tenant" job covering index, logs, caches, backups policy |

### Case 7: Voice assistant for field technicians

**Constraints:** noisy sites, poor network, hands busy.

**Design:** speech-to-text → retrieval over manuals filtered by equipment model → short spoken answer + text → offline cache of the top procedures. Safety steps are read **verbatim** from the manual, never paraphrased. Latency target is strict, so stream and keep answers short.

## Java/Spring Boot comparison

If you have designed distributed systems, reuse that knowledge, and say what is new.

| AI design part | What you know from Java/Spring and Kafka | What is different |
|---|---|---|
| Model gateway | Spring Cloud Gateway with Resilience4j | Limits are in tokens, not only requests; a fallback model gives different answers |
| Tool services | `@Service` with `@PreAuthorize` and `@Transactional` | The caller is a model that can be manipulated |
| Ingestion pipeline | Kafka consumers, retries, dead-letter topic | Changing the embedding model means rebuilding everything |
| Approval flow | State machine, outbox, saga | Same patterns; use them |
| Observability | Micrometer, traces | Also record quality, tokens and cost |
| Testing | JUnit with fixed assertions | Add evaluation sets with pass rates |

In an interview, this is a strength: "The model is one unreliable dependency. I treat it like one, with timeouts, validation and idempotent actions around it."

## 7. Common mistakes, debugging, trade-offs

| Mistake | Better |
|---|---|
| Drawing boxes before asking | Clarify |
| Agent for everything | Simplest design |
| No numbers | Estimate |
| No evaluation plan | Always |
| "We add a guardrail" as the whole security answer | Identity, least privilege, approval, audit |
| Ignoring ingestion | It is half the work |
| No failure story | Degrade gracefully |

| Common trade-off | Question that decides it |
|---|---|
| Managed vs self-built RAG | Who will operate it? How special are the documents? |
| One big model vs routing | Is volume high enough to justify the complexity? |
| Sync vs async | Is a person waiting? |
| Cache vs fresh | How stale may an answer be, and are permissions the same? |
| Agent vs workflow | Are the steps known? |
| Autonomy vs approval | What does a mistake cost, and can it be undone? |

## 8. Interview questions

### Basic
**Q. What non-functional requirements matter for an LLM app?** Latency, availability, cost, quality, safety, privacy, scale.

**Q. Where is the usual bottleneck?** Model latency and token quota, then retrieval quality.

### Medium
**Q. How do you add a fallback model?** A model gateway with timeouts and circuit breaker; keep prompts tested on both models; mark degraded answers; check data rules for the second provider or region.

**Q. How do you keep an index fresh?** Change events or scheduled delta sync, hashes to re-embed only changes, deletion handling, and a freshness metric with an alert.

### Scenario
**Q. Design it, but the customer has no cloud.** On-premises: open-weight model on their GPUs or a small one, pgvector, containers, their identity provider. State honestly the quality and operations cost, and prove it on their eval set.

**Q. Halve the cost without losing quality.** Measure cost per component; trim context; cache; route; batch offline work; shorten output; and re-run evals after each change.

## 9. Hands-on task

Do one case per day, 45 minutes, spoken and drawn, recorded. Then score yourself:

| Item | 0 | 1 | 2 |
|---|---|---|---|
| Clarified goal and success | no | some | clear with metric |
| Estimated load and cost | no | partial | with assumptions stated |
| Design is the simplest that works | no | | yes |
| Went deep on the hardest part | no | shallow | deep |
| Evaluation plan | no | vague | metrics + data |
| Security and failure | no | listed | controls tied to design |
| Trade-offs and rollout | no | one | several, with a recommendation |

12 or more out of 14: ready.

## Revision sheet

- Clarify → requirements → estimate → design → deep dive → evaluate → secure → roll out.
- per second = daily / active seconds; peak = factor × average; tokens/min = peak × 60 × tokens per request.
- Chunks × (dimensions × 4 bytes) = raw vector size.
- Untrusted text + actions = approval.
- Always offer a degraded mode.

## Key terms

| Term | Meaning |
|---|---|
| Model gateway | Central routing and control for model calls |
| Semantic layer | Business definitions over raw data |
| Straight-through processing | Completed with no human step |
| System of record | The authoritative source for data |
| Noisy neighbour | One tenant hurting others |
