<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/hero-dark.svg">
  <img src="assets/hero-light.svg" alt="From your first line of Python to your first customer. AI Forward Deployed Engineer notes for freshers." width="100%">
</picture>

# AI Forward Deployed Engineer study notes

A **Forward Deployed Engineer** sits with a customer, finds the real problem, builds the AI solution and gets it running. These notes teach that job from the start, in simple English: 24 chapters, runnable code and 3 projects.

### [📕 Download the whole book as a PDF](pdf/FDE-Study-Notes.pdf)

### [🚉 Start reading at chapter 00](chapters/00-fde-role-and-roadmap.md)

## Where should you get on?

You need to know basic programming (loops and functions) in any language.

| If you... | Start here |
|---|---|
| 🔵 are new to Python | [Chapter 01](chapters/01-python.md), then go in order |
| 🔵 can already write Python | [Chapter 02](chapters/02-fastapi.md) |
| 🟣 can build APIs and want AI | [Chapter 11](chapters/11-llm-basics.md) |
| 🔴 have an interview soon | [Chapter 23](chapters/23-mock-interviews-revision.md), then fix your weak areas |

## The route

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/route-dark.svg">
  <img src="assets/route-light.svg" alt="Route map of the 24 chapters in order: build, cloud, AI, customer and proof." width="100%">
</picture>

The [roadmap](chapters/00-fde-role-and-roadmap.md) plans 3 months at 4 hours a day. Taking longer is fine.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/line-build-dark.svg">
  <img src="assets/line-build-light.svg" alt="Build line, chapters 00 to 05" width="100%">
</picture>

| Chapter | What you can do after it |
|---|---|
| **00** [The FDE role and roadmap](chapters/00-fde-role-and-roadmap.md) | Explain the job and follow a weekly plan |
| **01** [Python](chapters/01-python.md) | Write clean programs, from variables to async |
| **02** [FastAPI](chapters/02-fastapi.md) | Build an API with login, validation and tests |
| **03** [SQL and PostgreSQL](chapters/03-sql-postgresql.md) | Query data and explain why a query is slow |
| **04** [Git, Linux, testing, integrations](chapters/04-git-linux-testing-integrations.md) | Work in a team and connect to other systems |
| **05** [Docker](chapters/05-docker.md) | Package your app so it runs anywhere |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/line-cloud-dark.svg">
  <img src="assets/line-cloud-light.svg" alt="Cloud line, chapters 06 to 10" width="100%">
</picture>

| Chapter | What you can do after it |
|---|---|
| **06** [Cloud basics](chapters/06-cloud-basics.md) | Talk about availability, security and scaling |
| **07** [Virtual machines and networking](chapters/07-vms-and-networking.md) | Draw a private network |
| **08** [Storage and load balancers](chapters/08-storage-and-load-balancers.md) | Choose where data lives and share traffic |
| **09** [Containers and serverless](chapters/09-containers-and-serverless.md) | Pick a way to run your code |
| **10** [API gateway, identity and access](chapters/10-api-gateway-and-iam.md) | Control who can call what |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/line-ai-dark.svg">
  <img src="assets/line-ai-light.svg" alt="AI line, chapters 11 to 17" width="100%">
</picture>

| Chapter | What you can do after it |
|---|---|
| **11** [LLM basics](chapters/11-llm-basics.md) | Use prompts, structured output and tool calling |
| **12** [RAG](chapters/12-rag.md) | Answer questions from your own documents |
| **13** [AI agents and MCP](chapters/13-agents-and-mcp.md) | Let AI use tools, with limits |
| **14** [Evaluation, monitoring, cost](chapters/14-eval-observability-cost.md) | Show with numbers whether it works |
| **15** [AI security](chapters/15-ai-security.md) | Defend against prompt injection and data leaks |
| **16** [Microsoft Foundry](chapters/16-microsoft-foundry.md) | Explain how AI is built on Azure |
| **17** [AWS Bedrock](chapters/17-aws-bedrock.md) | Explain how AI is built on AWS |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/line-customer-dark.svg">
  <img src="assets/line-customer-light.svg" alt="Customer line, chapters 18 and 19" width="100%">
</picture>

| Chapter | What you can do after it |
|---|---|
| **18** [Customer discovery and demos](chapters/18-customer-discovery.md) | Ask good questions and handle pushback |
| **19** [System design case studies](chapters/19-ai-system-design.md) | Design an AI system on a whiteboard |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/line-proof-dark.svg">
  <img src="assets/line-proof-light.svg" alt="Proof line, chapters 20 to 23" width="100%">
</picture>

| Chapter | What you can do after it |
|---|---|
| **20** [Project 1: knowledge assistant](chapters/20-project-knowledge-assistant.md) | Show answers that respect permissions ([code](code/project1/)) |
| **21** [Project 2: support agent](chapters/21-project-support-agent.md) | Show an agent that acts safely ([code](code/project2/)) |
| **22** [Project 3: cloud agent](chapters/22-project-cloud-agent.md) | Run one agent for Foundry and Bedrock ([code](code/project3/)) |
| **23** [Mock interviews and revision](chapters/23-mock-interviews-revision.md) | Practise every kind of interview round |

## Study one chapter like this

1. **Read** why it matters, then the ideas.
2. **Type** the code yourself and run it.
3. **Break** it on purpose, then fix it.
4. **Say** your interview answers aloud before reading ours.
5. **Build** the hands-on task.
6. **Revise** with the one-page sheet the next day.

## Set up your computer

<details>
<summary><b>Show the setup commands (macOS, once)</b></summary>

<br>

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

</details>

## Before you trust these notes

> [!NOTE]
> These notes were written with AI help (Claude) in December 2026. Check important facts in the official documentation.

> [!WARNING]
> **No cloud deployment was tested.** Steps marked UNTESTED may need changes. Cloud services cost money, so set a budget alert and delete what you create.

> [!IMPORTANT]
> AI results shown here come from a small local model and very small test sets. Customer stories are made up. Interview questions are practice questions, not real company questions.

[Sources and dates](SOURCES.md) and [known gaps](COVERAGE.md). Found a mistake? [Open an issue](https://github.com/Nayeemshaik29/ai-fde-study-notes/issues).
