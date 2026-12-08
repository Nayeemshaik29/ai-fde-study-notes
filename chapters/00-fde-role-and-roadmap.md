# 00. The FDE role and your 3-month roadmap

[Index](../README.md) · Next: [01 Python](01-python.md)

## 1. What is a Forward Deployed Engineer?

**Simple words:** an engineer who sits with the customer, finds the real problem, builds the solution inside the customer's world, and makes it work in production.

**Technical term:** **Forward Deployed Engineer (FDE)**. Some companies call it Applied AI Engineer, AI Deployment Engineer, AI Implementation Engineer or Customer Engineer. The title matters less than the work. Read the job description.

"Forward deployed" means you work at the customer's side (their data, their cloud, their rules), not only inside your own company's product team.

An **AI FDE** does this mainly with large language models (LLMs): retrieval, agents, evaluation, security, deployment.

### How it differs from nearby roles

| Role | Main output | Writes production code? | Owns the customer outcome? |
|---|---|---|---|
| Software Engineer (product) | Features for all users | Yes | Usually not directly |
| **FDE** | A working system for a specific customer | **Yes** | **Yes** |
| Solutions Architect | Design and advice | Sometimes | Shared |
| Sales / Pre-sales Engineer | Demos and proofs that help a sale | Prototypes | The sale |
| Consultant | Analysis and plans | Rarely | The recommendation |
| Support Engineer | Fixes for reported issues | Sometimes | The ticket |

Company usage varies. Some "FDE" postings are really pre-sales. Ask in the first call: *"What share of the time is writing code that runs in production?"*

## 2. What an FDE does

```mermaid
flowchart LR
    A[Discovery<br/>find the real problem] --> B[Scoping<br/>smallest useful slice]
    B --> C[Prototype<br/>on real-like data]
    C --> D[Evaluate<br/>is it good enough?]
    D -->|no| C
    D -->|yes| E[Productionise<br/>security, scale, monitoring]
    E --> F[Adoption<br/>train users, measure value]
    F --> G[Feed back<br/>to your product team]
    G -.-> A
```

### A typical week (illustrative, not a statistic)

| Day | Morning | Afternoon |
|---|---|---|
| Mon | Customer stand-up, review last week's eval scores | Fix retrieval for failing questions |
| Tue | Discovery interview with 3 end users | Write a one-page problem statement |
| Wed | Build an integration with their ticket system | Security review with their IT team |
| Thu | Load test and cost estimate | Pair with their developer for handover |
| Fri | Demo to the sponsor | Write notes: what repeats and should become product |

### Daily work as a table

| Activity | What it looks like | Chapter |
|---|---|---|
| Discovery | Ask why, watch users work, define success numbers | [18](18-customer-discovery.md) |
| Building | Python or Java services, APIs, SQL, integrations | [01](01-python.md)–[05](05-docker.md) |
| Deploying | Containers, cloud, identity, networking | [06](06-cloud-basics.md)–[10](10-api-gateway-and-iam.md) |
| AI engineering | Prompting, RAG, agents, tool calling | [11](11-llm-basics.md)–[13](13-agents-and-mcp.md) |
| Proving quality | Eval sets, traces, cost and latency | [14](14-eval-observability-cost.md) |
| Gaining trust | Threat model, access control, data handling | [15](15-ai-security.md) |
| Communicating | Demos, trade-offs, saying no politely | [18](18-customer-discovery.md) |

## 3. A worked customer conversation

*Made-up example for learning.*

> **Sponsor (Head of Support):** We want an AI chatbot.
>
> **FDE:** Happy to look at that. What happens today that made you want it?
>
> **Sponsor:** Agents take too long to answer.
>
> **FDE:** Which part takes long: finding the answer, writing it, or getting approval?
>
> **Sponsor:** Finding it. We have policy PDFs, a wiki and old tickets.
>
> **FDE:** How would we know in six weeks that it worked?
>
> **Sponsor:** Faster replies without more wrong answers.
>
> **FDE:** Good. Could we measure the current handling time and error rate this week? Then my proposal: first an assistant for **your agents**, not for your customers. It finds the passage and shows the source. A human still sends the reply.
>
> **Sponsor:** Why not customer-facing?
>
> **FDE:** A wrong answer to a customer is expensive. With your agents in the loop we learn where it fails, safely. When the scores are good, we open it up for the easiest question types.

What the FDE did: moved from a **solution** ("chatbot") to a **problem** ("finding answers is slow"), asked for a **success measure**, and proposed a **safe first slice**.

## 4. The answer framework you will use everywhere: **CLEAR**

| Letter | Meaning | Example question |
|---|---|---|
| **C** | Customer and context | Who uses this? What do they do today? |
| **L** | Limits | Data sensitivity, budget, deadline, cloud, compliance? |
| **E** | Expected outcome | Which number should change, and by how much? |
| **A** | Approach | Smallest slice first, then what? |
| **R** | Risks and review | What can go wrong? How will we measure and roll back? |

This is a memory aid made for these notes, not an industry standard.

## 5. What current job postings ask for

Checked on 2026-12-08. Links and details are in [SOURCES.md](../SOURCES.md).

- **OpenAI, FDE (San Francisco):** the posting asks for 5+ years of engineering or technical deployment experience with customer-facing work, production code in Python and JavaScript or similar, LLM systems in production, and up to 50% travel. ([posting](https://openai.com/careers/forward-deployed-engineer-(fde)-sf-san-francisco/))
- **India:** roundup pages list FDE roles in Bengaluru, Hyderabad and other cities. Many ask for 5+ years. Some are open to 0–2 years (for example, NeuraPath's list showed Prodigal "AI Agents" roles asking 1+ year, and some HighRadius roles in Hyderabad in a 0–2 range). ([roundup 1](https://neurapath.in/forward-deployed-engineer/jobs), [roundup 2](https://www.masaischool.com/blog/forward-deployed-engineer-jobs-in-india/))
- **Skills that repeat:** customer-facing work, AI agents, Python, LLMs, APIs, a major cloud, RAG, integrations.

Those roundup pages are run by course sellers and listings expire fast. Treat them as leads and confirm on the company's own careers page.

### Your realistic route

If you are a fresher or have under one year of experience, be honest with yourself:

1. **Direct FDE** at senior-heavy companies: unlikely now.
2. **Reachable targets:** entry or junior FDE, "AI engineer", "AI implementation/integration engineer", "customer engineer", and AI delivery roles.
3. **Inside your current company:** ask for a customer-facing generative AI project. Internal moves value proof over years. This is often the fastest route.
4. **Always:** three working projects with evals and a 3-minute demo each.

## 6. How FDE interviews usually look

Prep sites describe these rounds. They are **second-hand guides, not official company processes**. Always ask your recruiter.

```mermaid
flowchart LR
    R[Recruiter screen] --> H[Hiring manager]
    H --> C[Coding]
    C --> T[Take-home build<br/>some companies]
    T --> S[System design]
    S --> D[Decomposition<br/>vague customer problem]
    D --> M[Customer role-play]
    M --> B[Behavioural]
```

| Round | What it tests | Where to prepare |
|---|---|---|
| Coding | Clean Python, data handling, APIs | [01](01-python.md), [02](02-fastapi.md), [03](03-sql-postgresql.md) |
| Take-home | End-to-end build, tests, README, trade-offs | [20](20-project-knowledge-assistant.md)–[22](22-project-cloud-agent.md) |
| System design | RAG and agent architecture, cost, safety | [19](19-ai-system-design.md) |
| Decomposition | Turning a vague problem into a plan | [18](18-customer-discovery.md) |
| Role-play | Listening, pushback, honesty | [18](18-customer-discovery.md) |
| Behavioural | Ownership, ambiguity, learning | [23](23-mock-interviews-revision.md) |

Source guides: [Aced](https://www.aced.io/blog/forward-deployed-engineer-interview-the-definitive-2026-guide-fde), [DEV article](https://dev.to/manduks/forward-deployed-engineer-interview-questions-2026-every-round-with-real-examples-4klc).

## 7. Your 3-month roadmap (4 hours a day, about 360 hours)

```mermaid
gantt
    title 13 weeks from 2026-12-14
    dateFormat YYYY-MM-DD
    axisFormat %d %b
    section Month 1 Build
    Python and FastAPI           :a1, 2026-12-14, 21d
    SQL, Git, Linux, Docker      :a2, after a1, 7d
    section Month 2 Cloud and AI
    Cloud 06-10                  :b1, 2027-01-11, 10d
    LLM and RAG, Project 1       :b2, after b1, 14d
    Agents, evals, security      :b3, after b2, 11d
    section Month 3 Platform and Interview
    Project 2                    :c1, 2027-02-15, 7d
    Foundry, Bedrock, Project 3  :c2, after c1, 14d
    Discovery, design, mocks     :c3, after c2, 14d
```

| Week | Study | Build (proof) | Exit check |
|---|---|---|---|
| 1 | Ch 01 basics, OOP, errors | 10 small Python programs | Rewrite one Java class idiomatically |
| 2 | Ch 01 typing, async; Ch 02 start | A CRUD API | Explain `async` without notes |
| 3 | Ch 02 auth, tests | API with JWT and 10 tests | Pass all tests from a fresh clone |
| 4 | Ch 03, 04, 05 | Dockerised API + Postgres | `docker compose up` works first time |
| 5 | Ch 06, 07, 08 | Draw an HA design for your API | Explain VNet, subnet, NSG, load balancer |
| 6 | Ch 09, 10, 11 | Local LLM script with tool calling | Explain the tool loop on a whiteboard |
| 7 | Ch 12 | Project 1 ingest and retrieval | Retrieval hit rate measured |
| 8 | Ch 20, 14 | Project 1 with evals | 3-minute demo recorded |
| 9 | Ch 13, 15 | An MCP server; injection tests | Show an attack and your defence |
| 10 | Ch 21 | Project 2 | Eval suite passes in CI |
| 11 | Ch 16, 17 | Project 3 locally; cloud only with a budget alert | Explain Foundry vs Bedrock |
| 12 | Ch 18, 19 | 4 timed design cases | Record yourself; cut filler |
| 13 | Ch 23 | 5 mock interviews, applications | Revision sheets from memory |

**If you fall behind:** cut GCP details, then AWS depth. Never cut Python, RAG, agents, evals or the demos.

**Job applications:** start in week 9, not after week 13. Interviews teach you what to fix.

## 8. Common mistakes

| Mistake | Better |
|---|---|
| Studying tools for months, building nothing | Build in week 1 |
| Saying "AI agent" for a single prompt call | Use exact words |
| Demo only the happy path | Show a failure and how the system handles it |
| Hiding that you do not know | "I have not used it. Here is how I would find out." |
| Promising accuracy before measuring | "Let us build an eval set first." |

## 9. Interview questions

### Basic
**Q. What is an FDE?**
A. An engineer who owns a customer outcome end to end. I find the problem with the users, build in their environment, get it to production, and bring repeated needs back to the product team.

**Q. Why FDE and not backend engineer?**
A (use your own facts). "I like backend work, and I have built event-driven services with failure handling. What I want more of is the step before code: understanding why something is needed, and the step after: seeing users adopt it."

### Medium
**Q. A customer wants 100% accuracy. What do you say?**
A. No LLM system can promise that. I ask what a wrong answer costs, then design for it: cite sources, refuse when evidence is weak, keep a human approval step for risky actions, and measure on their own questions. We agree on a target per question type.

**Q. How do you decide what to build first?**
A. The slice with high user pain, available data, low risk if wrong, and a number we can measure in weeks.

### Scenario
**Q. Two days before the demo, the customer's data export is broken. What do you do?**
A. Tell the sponsor today, not on demo day. State the impact and options: demo on a smaller verified sample, clearly labelled; or move the date. Meanwhile ask their data owner for the fix with an exact example of the broken rows. I never show fake data as if it were real.

## 10. Hands-on task

1. Pick one problem you have seen (for example, finding runbook steps during a support incident). Do **not** use confidential client details.
2. Write one page with the CLEAR framework.
3. Record a 2-minute spoken version. Listen once. Rewrite.

## Revision sheet

- FDE = customer outcome + production code.
- Loop: discover → scope → prototype → evaluate → productionise → adopt → feed back.
- CLEAR: Context, Limits, Expected outcome, Approach, Risks.
- Move from solution words to problem words.
- Smallest safe slice, human in the loop first.
- Use what you already know (any backend, database or security skill) as your edge.
- Do not skip: Python, agents, RAG, evals, one cloud.

## Key terms

| Term | Meaning |
|---|---|
| Discovery | Finding the real problem before building |
| Scoping | Deciding what is in and out |
| Pilot / PoC | A limited trial / a proof that something is possible |
| Production | The real system that real users depend on |
| Sponsor | The person who pays for or backs the project |
| Adoption | Users actually using it |
| Human in the loop | A person checks or approves before the effect happens |
