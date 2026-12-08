# AI Forward Deployed Engineer: study notes for freshers

Learn to build AI applications for real customers, from Python basics to interview practice. Written in simple English.

**[Download everything as one PDF](pdf/FDE-Study-Notes.pdf)** · [Start with chapter 00](chapters/00-fde-role-and-roadmap.md)

## What is a Forward Deployed Engineer?

An engineer who works with a customer, finds the real problem, builds the AI solution and gets it running. It needs coding, cloud, AI and clear talking.

## Is this for you?

| You | Start at |
|---|---|
| New to Python, know a little programming | [Chapter 01](chapters/01-python.md), then go in order |
| Know Python and APIs | [Chapter 06](chapters/06-cloud-basics.md) or [chapter 11](chapters/11-llm-basics.md) |
| Interview is soon | [Chapter 23](chapters/23-mock-interviews-revision.md), then fill your weak areas |

You should already know basic programming (loops, functions) in any language. Many chapters compare with Java and Spring Boot. If you do not know Java, skip those parts.

## The path

```mermaid
flowchart LR
    A[Python, APIs,<br/>SQL, Git, Docker<br/>01-05] --> B[Cloud<br/>06-10]
    B --> C[LLMs, RAG,<br/>agents, security<br/>11-15]
    C --> D[Foundry and<br/>Bedrock<br/>16-17]
    D --> E[Customers and<br/>system design<br/>18-19]
    E --> F[3 projects<br/>20-22]
    F --> G[Interviews<br/>23]
```

The plan in [chapter 00](chapters/00-fde-role-and-roadmap.md) is 3 months at 4 hours a day. Take longer if you need to. Understanding is more important than speed.

## Chapters

### Basics

| # | Chapter | You will learn |
|---|---|---|
| 00 | [The FDE role and roadmap](chapters/00-fde-role-and-roadmap.md) | What the job is, week-by-week plan |
| 01 | [Python](chapters/01-python.md) | From variables to async |
| 02 | [FastAPI](chapters/02-fastapi.md) | REST APIs, login, validation, tests |
| 03 | [SQL and PostgreSQL](chapters/03-sql-postgresql.md) | Queries, joins, indexes, transactions |
| 04 | [Git, Linux, testing, integrations](chapters/04-git-linux-testing-integrations.md) | Daily tools, webhooks, OAuth, retries |
| 05 | [Docker](chapters/05-docker.md) | Images, containers, Compose |

### Cloud

| # | Chapter | You will learn |
|---|---|---|
| 06 | [Cloud basics](chapters/06-cloud-basics.md) | Availability, security, scaling (Azure first, then AWS and Google) |
| 07 | [Virtual machines and networking](chapters/07-vms-and-networking.md) | Servers and networks |
| 08 | [Storage and load balancers](chapters/08-storage-and-load-balancers.md) | Where data lives, how traffic is shared |
| 09 | [Containers and serverless](chapters/09-containers-and-serverless.md) | Ways to run your code |
| 10 | [API gateway, identity and access](chapters/10-api-gateway-and-iam.md) | Who can call what |

### AI

| # | Chapter | You will learn |
|---|---|---|
| 11 | [LLM basics](chapters/11-llm-basics.md) | Tokens, prompts, structured output, tool calling |
| 12 | [RAG](chapters/12-rag.md) | Answering from your own documents |
| 13 | [AI agents and MCP](chapters/13-agents-and-mcp.md) | AI that uses tools |
| 14 | [Evaluation, monitoring, cost](chapters/14-eval-observability-cost.md) | Knowing if it works |
| 15 | [AI security](chapters/15-ai-security.md) | Prompt injection and data leaks |
| 16 | [Microsoft Foundry](chapters/16-microsoft-foundry.md) | AI on Azure |
| 17 | [AWS Bedrock](chapters/17-aws-bedrock.md) | AI on AWS |

### Customers, projects, interviews

| # | Chapter | You will learn |
|---|---|---|
| 18 | [Customer discovery and demos](chapters/18-customer-discovery.md) | Asking, explaining, handling pushback |
| 19 | [System design case studies](chapters/19-ai-system-design.md) | Designing AI systems |
| 20 | [Project 1: knowledge assistant](chapters/20-project-knowledge-assistant.md) | RAG with permissions ([code](code/project1/)) |
| 21 | [Project 2: support agent](chapters/21-project-support-agent.md) | An agent that acts safely ([code](code/project2/)) |
| 22 | [Project 3: cloud agent](chapters/22-project-cloud-agent.md) | Foundry and Bedrock ([code](code/project3/)) |
| 23 | [Mock interviews and revision](chapters/23-mock-interviews-revision.md) | Practice and quick sheets |

## Setup (macOS, once)

You need Python 3.13, [uv](https://docs.astral.sh/uv/), Docker Desktop and [Ollama](https://ollama.com/), which runs a free AI model on your computer. On Windows or Linux the commands differ a little; these notes were tested only on macOS.

```bash
git clone https://github.com/Nayeemshaik29/ai-fde-study-notes.git
```

```bash
cd ai-fde-study-notes
```

```bash
uv venv -p 3.13 .venv
```

```bash
source .venv/bin/activate
```

```bash
uv pip install -r code/requirements.txt
```

```bash
ollama pull llama3.2:3b
```

```bash
ollama pull nomic-embed-text
```

Some chapters need a local database:

```bash
docker run -d --name fdenotes-pg -p 127.0.0.1:5499:5432 -e POSTGRES_PASSWORD=dev -e POSTGRES_DB=notes pgvector/pgvector:pg17
```

First check:

```bash
python code/ch01/basics.py
```

## How to study a chapter

1. Read "Why it matters" and the concepts.
2. Type the code yourself and run it.
3. Break it on purpose, then fix it.
4. Answer the interview questions aloud before reading the answers.
5. Do the hands-on task.
6. Next day, read the revision sheet.

## Please know before you use these notes

- **Written with AI help** (Claude) in December 2026. Check important facts with the official documentation.
- **No cloud deployment was tested.** Steps marked **UNTESTED** may need changes. Cloud services cost money: set a budget alert and delete what you create.
- AI results shown here come from a small local model and very small test sets.
- Customer stories are made up. Interview questions are practice questions, not real company questions.

More: [Sources and dates](SOURCES.md) · [Known gaps](COVERAGE.md)

If you find a mistake, please open an issue.
