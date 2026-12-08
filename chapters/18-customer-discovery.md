# 18. Customer discovery, problem breakdown, demos, handling pushback

[Index](../README.md) · Previous: [17](17-aws-bedrock.md) · Next: [19 System design](19-ai-system-design.md)

All customer conversations below are **made up for practice**. None is your experience. Never retell one as something you did.

## 1. Why it matters

Many engineers can build. An FDE must first find **what** to build, then earn trust. Prep guides say the "decomposition" and customer role-play rounds are where candidates often fail by jumping to a solution.

## 2. Discovery

### 2.1 The goal

Leave the meeting able to write one sentence:

> **[Who]** struggles to **[do what]** because **[cause]**, which costs **[impact]**. We will know it is solved when **[measure]**.

### 2.2 Question bank

| Area | Questions |
|---|---|
| Problem | What happens today? Walk me through the last time. What made you look at this now? |
| Users | Who does this work? How many? Can I watch one of them? |
| Value | What does it cost today? What changes if it works? |
| Success | Which number should move? What is it now? Who decides it worked? |
| Data | Where is it? Who owns it? How fresh, how clean? Can I see a sample? |
| Systems | What must we connect to? Is there an API? Which cloud and identity provider? |
| Risk | What is the worst thing a wrong answer can do? What data is sensitive? |
| Constraints | Deadline, budget, regions, compliance, languages? |
| People | Who approves? Who might object? Who will operate it after us? |
| History | Has this been tried? What happened? |

Ask **open** questions, then be quiet. Ask for the **last real example**, not opinions about the future.

### 2.3 Listening pattern: **echo, probe, confirm**

- **Echo:** "So agents search three places for one answer."
- **Probe:** "Which of the three fails them most often?"
- **Confirm:** "If we fix only the policy search, is that still worth it?"

### 2.4 Worked conversation 1: vague request

> **Customer:** We need GenAI in our claims process.
>
> **FDE:** Glad to. Could you walk me through the last claim that went badly?
>
> **Customer:** A motor claim took 12 days. The documents sat unread.
>
> **FDE:** Unread because nobody got to them, or because reading them takes long?
>
> **Customer:** Both. A handler reads maybe 30 pages per claim.
>
> **FDE:** What does the handler do with those pages? What do they need to find?
>
> **Customer:** Policy number, date of loss, repair estimate, and anything suspicious.
>
> **FDE:** The first three are specific facts we could extract and show with the page they came from. "Suspicious" is a judgment; I would not automate it at first. How many claims arrive per day, and how long does the reading take now?
>
> **Customer:** I would have to check.
>
> **FDE:** Could we sit with one handler for an hour on Thursday and time five claims? Then we have a real starting number. Also, may I get ten sample claims with personal details removed?

**What worked:** a concrete example; separating extraction from judgment; asking for a baseline and data; a small next step with a date.

### 2.5 Worked conversation 2: the user disagrees with the sponsor

> **Sponsor:** Agents will love the auto-reply.
>
> **Agent (later, alone):** If it sends wrong replies, customers shout at **me**.
>
> **FDE:** What would make it useful to you instead?
>
> **Agent:** Draft it, show where it got the facts, and let me edit.
>
> **FDE (to sponsor):** The people who would use it want drafts, not auto-send. I suggest we start there, track how often drafts are sent unchanged, and use that number to decide when any category can be automated.

**What worked:** talked to real users, brought their concern as data, offered a path to the sponsor's goal.

## 3. Problem breakdown (decomposition)

### 3.1 The framework: **GUDSMR**

| Step | Do | Minutes in a 45-minute round |
|---|---|---|
| **G**oal | Restate; ask about success and constraints | 8 |
| **U**sers | Who, workflow today, pain | 5 |
| **D**ata | Sources, quality, access, sensitivity | 7 |
| **S**lice | Options, then pick the first one and say why | 8 |
| **M**ake | Components, data model, APIs | 12 |
| **R**isk and rollout | Failures, evaluation, pilot, next steps | 5 |

(A memory aid made for these notes.)

```mermaid
flowchart TD
    A[Vague problem] --> B[Clarify goal and measure]
    B --> C[Map users and current workflow]
    C --> D[Find the data]
    D --> E[List 3 possible slices]
    E --> F{Score: pain, data ready,<br/>risk, time to value}
    F --> G[Build the best one]
    G --> H[Evaluate with users]
    H --> I{Good enough?}
    I -->|no| D
    I -->|yes| J[Roll out, then next slice]
```

### 3.2 Scoring slices

| Slice | Pain | Data ready | Risk if wrong | Time to value |
|---|---|---|---|---|
| Extract 3 claim fields with page links | High | High | Low (human checks) | 3 weeks |
| Fraud suspicion score | High | Low | High | Months |
| Chatbot for claimants | Medium | Medium | High | 2 months |

Pick the first. Say what you are **not** doing, and why.

### 3.3 Worked example, spoken

*Prompt: "A hospital wants to reduce the time nurses spend on paperwork."*

> "Before designing, a few questions. Which paperwork takes the most time: shift handover, discharge summaries, or insurance forms? And what would success be: minutes per shift?
>
> Assume it is **shift handover notes**. Users are nurses at shift change, often on a phone or a shared terminal, in a hurry.
>
> Data: electronic records, vitals, medication charts, free-text notes. This is health data, so access must follow their existing roles, and I need to know where processing may happen.
>
> Slices: (a) a draft handover summary from the last 12 hours of records, which the nurse edits and signs; (b) voice dictation; (c) auto-filling insurance forms. I choose (a): daily pain, data already digital, and a nurse reviews it.
>
> Design: a read-only integration with the records system, collect structured data for one patient with the nurse's own permissions, the model writes a draft in a fixed format where each line links to its source record, the nurse edits and approves, we store the final note.
>
> Biggest risk: an omitted allergy or a wrong dose. So allergies and medications are **copied from structured data by code**, not written by the model. We evaluate on past, de-identified shifts with senior nurses grading omissions.
>
> Rollout: one ward, two weeks, measure minutes per handover and edits per draft. Then decide."

Notice the strongest move: **taking the dangerous part away from the model**.

## 4. Demos

### 4.1 Structure (10 minutes)

| Time | Part |
|---|---|
| 1 min | Their problem, in their words |
| 1 min | What you will show and what you will not |
| 5 min | One real user story, start to finish |
| 1 min | A hard case: it says "I don't know", or asks for approval |
| 1 min | Evidence: eval numbers with sample size, and limits |
| 1 min | Next step and the decision you need |

### 4.2 Rules

- Use realistic, safe data. Label synthetic data.
- Never fake a feature. Say "mocked" for mocked parts.
- Prepare a recorded backup, and say it is a recording if you use it.
- Test on their network and screen size.
- Show the source behind answers.
- Stop and let them try **only** when you can handle the result.

### 4.3 When the demo breaks

> "That is not the answer we want. I will note it as a test case. Let me show how you can see why: here is what it retrieved. It picked last year's document. That is a fix on our side in ingestion."

Calm diagnosis builds more trust than a perfect demo.

### 4.4 A 3-minute project demo script (for your own projects)

1. "The problem is …" (20 s)
2. Ask a question; show the answer with citation. (40 s)
3. Ask as another user; show they cannot see it. (30 s)
4. Ask something unanswerable; show refusal. (20 s)
5. Show the eval report and one failure you have not fixed. (40 s)
6. "With a real customer, next I would …" (30 s)

## 5. Handling pushback

### 5.1 Framework: **LACE**

| Step | Example |
|---|---|
| **L**isten fully | Do not interrupt |
| **A**cknowledge | "That is a fair concern." |
| **C**larify the real worry | "Is it the accuracy, or who is blamed when it is wrong?" |
| **E**vidence and options | "Here is what we measured, and two ways forward." |

### 5.2 Ten pushbacks with model answers

| Pushback | Answer idea |
|---|---|
| "AI makes things up." | "It can. That is why answers cite sources, it refuses without evidence, and we measure error rate on your questions. What error would be unacceptable?" |
| "We cannot send data outside." | "Understood. Which rule applies? Options: your cloud tenant with private networking, a model hosted in your environment, or masking. Let us check them with your security team." |
| "It is too expensive." | "Compared with what? Here is cost per resolved task and the current cost. We can also route simple cases to a cheaper model and measure quality." |
| "Make it 100% accurate." | "I cannot promise that, and I would doubt anyone who does. We can set a target per task and keep human review where errors are costly." |
| "Why not just use a public chatbot?" | "For drafting general text it may be enough. It does not know your documents, enforce your permissions, or act in your systems with an audit trail." |
| "Our team will lose jobs." | "That is a serious worry and a decision for your leadership, which I should not answer for them. What I can say is what the tool does and does not do, and that the people doing the work should help design it." |
| "Can you add this by Friday?" | "Here is what Friday can hold if we drop X, or the full item by the 20th. Which matters more?" |
| "Your competitor says they can." | "Possibly. I suggest both are tested on the same 50 questions from your team." |
| "The last AI project failed." | "What happened? I would like to avoid the same causes." |
| "Just give it admin access." | "Let me show what could happen if a malicious document steered it. Here is a narrower setup that still does the job." |

### 5.3 Worked conversation 3: saying no

> **Customer:** Auto-approve refunds from day one.
>
> **FDE:** I understand why: it removes the queue. My concern is that we have not measured how often it judges wrongly, and refunds are hard to reverse. Can we do this: for two weeks it proposes and your team approves with one click. We compare. For categories where the proposal matched your team, we automate below an amount you choose.
>
> **Customer:** My director wants automation now.
>
> **FDE:** Then let us give the director the real choice: automate now with unknown error rate and a daily cap, or in two weeks with evidence. I recommend the second, and I will write both options on one page. If you choose the first, I will build the cap and a kill switch.

**What worked:** respect, a clear recommendation, a real alternative, and the decision left with the person who owns the risk. If something is unsafe or unlawful, say no and escalate.

### 5.4 Delivering bad news

Early, plain, with impact and options:

> "The scanned contracts are not readable by our current parser. About a third of your documents are scans. Impact: answers will miss them. Options: add OCR (one week), or launch without them and label it. I recommend OCR."

(Illustrative numbers.)

## 6. Written artefacts

### One-page scope template

```text
Problem:      <who, struggles with what, because, costing>
Success:      <metric, today, target, who judges, date>
In scope:     <3 bullets>
Out of scope: <3 bullets>
Data:         <sources, owner, sensitivity, access>
Approach:     <5 lines>
Risks:        <risk → control>
Plan:         <week-by-week, with demo dates>
Needed from you: <people, access, samples, decisions>
```

### Meeting summary (send the same day)

```text
Decided: ...
Open questions (owner, date): ...
Next step: ...
Please correct anything I got wrong by <day>.
```

## 7. Common mistakes

| Mistake | Instead |
|---|---|
| Solution in minute one | Clarify first |
| Only talking to the sponsor | Watch users |
| Asking "would you use it?" | "Show me the last time" |
| Jargon | Their words |
| Saying yes to everything | Trade-offs |
| Hiding limits | State them early |
| No written follow-up | Summary same day |

## 8. Practice questions with model answers

**Basic: What do you do in the first week with a new customer?**
Meet sponsor and users, watch the work, get data and access samples, agree the success measure, write the one-page scope.

**Medium: The customer cannot say what success is.**
Offer candidates: time per task, error rate, volume handled. Measure today for a few days, then agree a target. Without a baseline we cannot prove value.

**Medium: Two departments want different things.**
Make the conflict visible with the sponsor, score both on pain, data, risk and time, and ask the sponsor to decide. Do not quietly build both badly.

**Scenario: Mid-project you learn the real problem is bad data entry, not search.**
Say so with evidence. Propose the cheaper fix (a validation form) even if it needs less AI. Long-term trust is worth more than a larger scope.

**Scenario: A user is angry in a demo.**
Listen, thank them, restate the concern, ask for the specific case, commit to a date to reply, and keep the commitment.

## 9. Hands-on task

1. With a friend as "customer", run three 20-minute discovery calls from these prompts: *college placement office*, *apartment maintenance requests*, *a clinic's appointment no-shows*. The friend should be vague and change their mind once.
2. After each, write the one-sentence problem and the one-page scope within 30 minutes.
3. Record one decomposition answer per day for two weeks. Count how many questions you ask before proposing anything.

## Revision sheet

- Problem sentence: who, what, because, cost, measure.
- Ask for the last real example. Watch users. Get data early.
- GUDSMR: Goal, Users, Data, Slice, Make, Risk.
- Demo: their problem → one story → hard case → evidence → ask.
- LACE: Listen, Acknowledge, Clarify, Evidence/options.
- Give the dangerous part to code or a human.
- Write it down the same day.

## Key terms

| Term | Meaning |
|---|---|
| Baseline | The measure before you change anything |
| Stakeholder | Anyone affected or with influence |
| Scope creep | Work growing without agreement |
| Champion | A person inside who pushes adoption |
| Acceptance criteria | Conditions that must be true to call it done |
