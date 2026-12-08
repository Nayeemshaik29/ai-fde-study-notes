# 01. Python

[Index](../README.md) · Previous: [00](00-fde-role-and-roadmap.md) · Next: [02 FastAPI](02-fastapi.md)

## 1. Why it matters for an FDE

Most AI SDKs, examples and customer data scripts are in Python. FDE postings often name it.

**Customer example (made up):** an insurer asks, "Can your model read our 3,000 claim notes?" You write a 60-line script that same afternoon: read the CSV, call the model with limited concurrency, validate the answers, write a report. That speed wins trust. In Java you could do it too, but with more setup.

You do not need to become a Python expert. You need to write **clear, typed, tested** Python.

## 2. Concepts: simple words, then the term

| Simple words | Technical term |
|---|---|
| A name tag on an object | **Variable** (a reference) |
| What kind of thing it is | **Data type** |
| Changes in place or not | **Mutable / immutable** |
| A reusable recipe | **Function** |
| A blueprint that holds data and actions | **Class** (object-oriented programming, **OOP**) |
| A signal that something went wrong | **Exception** |
| A private box of libraries for one project | **Virtual environment** |
| A tool that downloads libraries | **Package manager** |
| Labels saying what type you expect | **Type hints** |
| Doing other work while waiting | **Asynchronous programming** (`async`/`await`) |

Python is **interpreted** (run by the `python` program, compiled to bytecode behind the scenes) and **dynamically typed** (types belong to objects, checked when the line runs). It is also **strongly typed**: `"1" + 1` is an error.

Indentation is part of the syntax. Use 4 spaces.

## 3. Diagrams

**Architecture: what runs your code**

```mermaid
flowchart TB
    subgraph Project
        SRC[your .py files]
        PT[pyproject.toml<br/>declared dependencies]
        LOCK[uv.lock<br/>exact versions]
    end
    subgraph Venv[".venv (virtual environment)"]
        INT[Python interpreter]
        LIB[site-packages<br/>installed libraries]
    end
    PT --> UV[uv / pip] --> LIB
    LOCK --> UV
    PYPI[(PyPI<br/>package index)] --> UV
    SRC --> INT
    INT --> LIB
```

**Flow: how `async` handles two slow calls**

```mermaid
sequenceDiagram
    participant L as Event loop
    participant A as Task A
    participant B as Task B
    participant N as Network
    L->>A: run
    A->>N: send request A
    A-->>L: await (pause)
    L->>B: run
    B->>N: send request B
    B-->>L: await (pause)
    N-->>L: A answered
    L->>A: resume
    N-->>L: B answered
    L->>B: resume
```

One thread. Tasks give up control only at `await`.

## 4. Key components

| Component | What it does | When to use |
|---|---|---|
| `list` | Ordered, mutable sequence | Default collection |
| `tuple` | Ordered, immutable | Fixed groups, dict keys |
| `dict` | Key → value | Lookups, JSON objects |
| `set` | Unique items | Membership tests, de-duplication |
| `str` / `bytes` | Text / raw data | Text vs files and network |
| Function | Reusable logic | Always before reaching for a class |
| Class | State + behaviour | When data and its rules belong together |
| `dataclass` | Class with generated `__init__`, `==`, repr | Plain data holders |
| Pydantic model | Data class that **validates at runtime** | External input: API bodies, LLM output |
| `Protocol` | "Anything with these methods" | Swappable parts, easy test fakes |
| Generator (`yield`) | Produces items one by one | Large files, streaming |
| Context manager (`with`) | Guaranteed cleanup | Files, connections, locks |
| `asyncio` | Concurrency for I/O | Many slow network calls |
| Threads / processes | Parallel work | Blocking libraries / heavy CPU |

## 5. How to use it

### 5.1 Variables, data types, functions, loops

File: [`code/ch01/basics.py`](../code/ch01/basics.py)

```python
"""Variables, data types, functions, loops. Run: python code/ch01/basics.py"""

# --- Variables: names that point to objects. No type declaration needed. ---
customer = "Acme Bank"        # str
open_tickets = 42             # int (no overflow in Python)
sla_hours = 4.5               # float
is_premium = True             # bool
owner = None                  # None is Java's null
print(type(customer).__name__, type(open_tickets).__name__, type(owner).__name__)

# --- Collections ---
tags = ["billing", "login", "billing"]          # list  (ArrayList)
point = ("ap-south", 3)                         # tuple (immutable record)
unique = set(tags)                              # set   (HashSet)
ticket = {"id": 101, "priority": "high"}        # dict  (HashMap, keeps insertion order)
print(sorted(unique), ticket["priority"], ticket.get("assignee", "unassigned"))

# --- Slicing: sequence[start:stop:step], stop is excluded ---
print(tags[0], tags[-1], tags[:2], customer[::-1])

# --- f-strings ---
print(f"{customer!r} has {open_tickets} tickets, SLA {sla_hours:.1f}h")

# --- Mutability: two names can share one list ---
a = [1, 2]
b = a            # same object, not a copy
b.append(3)
print(a, a is b, a == [1, 2, 3])


# --- Functions ---
def priority_score(severity: int, users: int, *, vip: bool = False) -> int:
    """Arguments after * must be passed by name. That makes calls readable."""
    score = severity * 10 + min(users, 100)
    return score * 2 if vip else score


print(priority_score(3, 250, vip=True))


def total(*amounts: float, **labels: str) -> str:
    """*args is a tuple, **kwargs is a dict."""
    return f"{sum(amounts)} {labels}"


print(total(10, 20.5, currency="INR"))


# --- The mutable default trap ---
def bad_add(item, bucket=[]):          # the list is created ONCE, at definition time
    bucket.append(item)
    return bucket


def good_add(item, bucket=None):
    bucket = [] if bucket is None else bucket
    bucket.append(item)
    return bucket


bad_add("a")
print("bad:", bad_add("b"), "| good:", good_add("b"))

# --- Loops ---
for index, tag in enumerate(tags, start=1):
    print(index, tag, end="; ")
print()

for name, value in ticket.items():
    print(f"{name}={value}", end=" ")
print()

retries = 0
while retries < 3:
    retries += 1
else:                      # runs when the loop ends without `break`
    print("gave up after", retries)

# --- Comprehensions (Java streams) ---
squares_of_even = [n * n for n in range(10) if n % 2 == 0]
by_tag = {t: tags.count(t) for t in unique}
lazy_sum = sum(len(t) for t in tags)   # generator: one item at a time
print(squares_of_even, dict(sorted(by_tag.items())), lazy_sum)


# --- Generators: produce values on demand. Used for streaming LLM output. ---
def chunks(text: str, size: int):
    for start in range(0, len(text), size):
        yield text[start:start + size]


print(list(chunks("forward deployed", 6)))

# --- match (like a Java switch with patterns) ---
match ticket:
    case {"priority": "high", "id": ticket_id}:
        print("page on-call for", ticket_id)
    case _:
        print("queue it")
```

Run it:

```bash
python code/ch01/basics.py
```

**Real output** (`code/ch01/basics.out`):

```text
str int NoneType
['billing', 'login'] high unassigned
billing billing ['billing', 'login'] knaB emcA
'Acme Bank' has 42 tickets, SLA 4.5h
[1, 2, 3] True True
260
30.5 {'currency': 'INR'}
bad: ['a', 'b'] | good: ['b']
1 billing; 2 login; 3 billing; 
id=101 priority=high 
gave up after 3
[0, 4, 16, 36, 64] {'billing': 2, 'login': 1} 19
['forwar', 'd depl', 'oyed']
page on-call for 101
```

Notes on the tricky lines:

- `b = a` does **not** copy. Use `a.copy()` (shallow) or `copy.deepcopy(a)`.
- `is` compares identity (same object). `==` compares value. Use `is` only for `None`, `True`, `False`.
- `/` always returns a float (`7 / 2 == 3.5`). `//` is floor division.
- Empty things are false: `0`, `""`, `[]`, `{}`, `None`.

### 5.2 OOP, exceptions, typing

File: [`code/ch01/oop_errors_typing.py`](../code/ch01/oop_errors_typing.py)

```python
"""OOP, exception handling, typing. Run: python code/ch01/oop_errors_typing.py"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Protocol, TypedDict


# --- Class basics ---
class Ticket:
    count = 0                                  # class attribute (Java static)

    def __init__(self, title: str, severity: int = 3):
        self.title = title                     # instance attribute
        self._severity = severity              # leading _ = "internal", by convention only
        Ticket.count += 1

    @property
    def severity(self) -> int:                 # read like a field, no getSeverity()
        return self._severity

    @severity.setter
    def severity(self, value: int) -> None:
        if not 1 <= value <= 5:
            raise ValueError("severity must be 1..5")
        self._severity = value

    @classmethod
    def urgent(cls, title: str) -> "Ticket":   # named constructor
        return cls(title, severity=1)

    @staticmethod
    def is_valid_title(title: str) -> bool:
        return bool(title.strip())

    def __repr__(self) -> str:                 # Java toString()
        return f"{type(self).__name__}({self.title!r}, sev={self.severity})"


class BugTicket(Ticket):                       # inheritance
    def __init__(self, title: str, stack_trace: str):
        super().__init__(title, severity=2)
        self.stack_trace = stack_trace


print(Ticket.urgent("Login down"), BugTicket("NPE", "..."), Ticket.count)


# --- Abstract class vs Protocol ---
class Notifier(ABC):                           # explicit "implements"
    @abstractmethod
    def send(self, message: str) -> str: ...


class EmailNotifier(Notifier):
    def send(self, message: str) -> str:
        return f"email: {message}"


class ChatModel(Protocol):                     # structural typing: no inheritance needed
    def complete(self, prompt: str) -> str: ...


class FakeModel:                               # never mentions ChatModel
    def complete(self, prompt: str) -> str:
        return f"echo: {prompt}"


def ask(model: ChatModel, question: str) -> str:
    return model.complete(question)


print(EmailNotifier().send("hi"), "|", ask(FakeModel(), "ping"))


# --- Dataclass: Java record with less typing ---
@dataclass(frozen=True)
class Money:
    amount: int                # store paise/cents as int, never float
    currency: str = "INR"


@dataclass
class Cart:
    items: list[Money] = field(default_factory=list)   # a new list per object

    def total(self) -> int:
        return sum(m.amount for m in self.items)


cart = Cart()
cart.items.append(Money(4999))
print(cart.total(), Money(1) == Money(1))


# --- TypedDict: types for a plain dict, such as a JSON payload ---
class Event(TypedDict):
    type: str
    ticket_id: int


def handle(event: Event) -> str:
    return f"{event['type']}#{event['ticket_id']}"


print(handle({"type": "created", "ticket_id": 7}))


# --- Exceptions ---
class CrmError(Exception):
    """Base error for our CRM integration."""


class CrmTimeout(CrmError):
    def __init__(self, seconds: float):
        super().__init__(f"CRM did not answer in {seconds}s")
        self.seconds = seconds


def fetch_customer(customer_id: int) -> dict:
    try:
        if customer_id == 0:
            raise TimeoutError("socket timed out")
        if customer_id < 0:
            raise ValueError("id must be positive")
        return {"id": customer_id}
    except TimeoutError as exc:
        raise CrmTimeout(2.0) from exc          # keep the original cause


for cid in (5, 0, -1):
    try:
        result = fetch_customer(cid)
    except CrmTimeout as exc:
        print("retry later:", exc, "| cause:", exc.__cause__)
    except ValueError as exc:
        print("caller bug:", exc)
    else:
        print("ok:", result)                    # only when no exception
    finally:
        print(f"  audit: looked up {cid}")      # always


# --- Context manager: Java try-with-resources ---
from contextlib import contextmanager
import time


@contextmanager
def timed(label: str):
    start = time.perf_counter()
    try:
        yield
    finally:
        print(f"{label} took {(time.perf_counter() - start) * 1000:.0f} ms")


with timed("sleep"):
    time.sleep(0.02)

# --- Type hints are NOT checked at runtime ---
print(Money("not a number").amount)             # runs! use Pydantic or mypy to catch this
```

**Real output** (`code/ch01/oop_errors_typing.out`):

```text
Ticket('Login down', sev=1) BugTicket('NPE', sev=2) 2
email: hi | echo: ping
4999 True
created#7
ok: {'id': 5}
  audit: looked up 5
retry later: CRM did not answer in 2.0s | cause: socket timed out
  audit: looked up 0
caller bug: id must be positive
  audit: looked up -1
sleep took 23 ms
not a number
```

The four OOP ideas, in Python terms:

| Idea | In Python |
|---|---|
| Encapsulation | `_name` convention plus `@property`. Nothing is truly private. |
| Inheritance | `class B(A)`; multiple inheritance is allowed and resolved by the **MRO** (method resolution order) |
| Polymorphism | **Duck typing**: if it has the method, it works |
| Abstraction | `ABC` with `@abstractmethod`, or `Protocol` |

Exception rules:

1. Catch the **narrowest** type you can handle.
2. Never write `except:` or `except Exception: pass`. It hides bugs.
3. Use `raise NewError(...) from exc` to keep the cause.
4. Python has no checked exceptions. Document what you raise.

### 5.3 Async

File: [`code/ch01/async_demo.py`](../code/ch01/async_demo.py)

```python
"""async/await. Run: python code/ch01/async_demo.py"""
import asyncio
import time


async def call_model(name: str, seconds: float) -> str:
    await asyncio.sleep(seconds)          # stands for network I/O; the loop runs others meanwhile
    return f"{name} done"


async def one_by_one():
    return [await call_model("a", 0.3), await call_model("b", 0.3)]


async def together():
    return await asyncio.gather(call_model("a", 0.3), call_model("b", 0.3))


async def limited(n: int, limit: int):
    """Customer APIs have rate limits. A semaphore caps calls in flight."""
    gate = asyncio.Semaphore(limit)

    async def one(i: int):
        async with gate:
            return await call_model(f"job{i}", 0.1)

    async with asyncio.TaskGroup() as group:        # if one fails, the rest are cancelled
        tasks = [group.create_task(one(i)) for i in range(n)]
    return [t.result() for t in tasks]


async def with_timeout():
    try:
        async with asyncio.timeout(0.1):
            await call_model("slow", 5)
    except TimeoutError:
        return "timed out, use fallback"


async def blocking_mistake():
    async def bad():
        time.sleep(0.3)                    # blocks the whole event loop

    async def good():
        await asyncio.to_thread(time.sleep, 0.3)   # move blocking work to a thread

    results = {}
    for label, fn in (("blocking", bad), ("to_thread", good)):
        start = time.perf_counter()
        await asyncio.gather(fn(), fn())
        results[label] = round(time.perf_counter() - start, 1)
    return results


async def main():
    for label, coro in (("sequential", one_by_one()), ("concurrent", together())):
        start = time.perf_counter()
        await coro
        print(f"{label}: {time.perf_counter() - start:.1f}s")
    start = time.perf_counter()
    done = await limited(6, 2)
    print(f"6 jobs, 2 at a time: {time.perf_counter() - start:.1f}s, {len(done)} results")
    print(await with_timeout())
    print(await blocking_mistake())


asyncio.run(main())
```

**Real output** (`code/ch01/async_demo.out`):

```text
sequential: 0.6s
concurrent: 0.3s
6 jobs, 2 at a time: 0.3s, 6 results
timed out, use fallback
{'blocking': 0.6, 'to_thread': 0.3}
```

Three rules:

1. `async def` creates a **coroutine**. It runs only when awaited or scheduled.
2. Never call blocking code (`time.sleep`, `requests.get`) inside `async def`. Use async libraries (`httpx.AsyncClient`) or `asyncio.to_thread`.
3. Always limit concurrency and set timeouts against customer systems.

The **GIL** (Global Interpreter Lock): in the standard CPython build, one thread runs Python bytecode at a time. So threads help with waiting (I/O), not with heavy CPU work. Python 3.13 added an optional free-threaded build without the GIL; do not assume a customer uses it.

### 5.4 Virtual environments and package management

**Problem:** project A needs library version 1, project B needs version 2. **Solution:** each project gets its own environment.

Built-in way (`venv` + `pip`):

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install httpx
```

```bash
pip freeze > requirements.txt
```

```bash
deactivate
```

Modern way with [uv](https://docs.astral.sh/uv/) (one tool for Python versions, environments, dependencies and a lock file):

```bash
uv init myservice
```

```bash
uv add httpx
```

```bash
uv add --dev pytest
```

```bash
uv run python -c "import httpx; print(httpx.__version__)"
```

```bash
uv sync
```

| File | Purpose | Commit it? |
|---|---|---|
| `pyproject.toml` | What you depend on (ranges) | Yes |
| `uv.lock` | Exact resolved versions | Yes |
| `.venv/` | Installed files | **No** |
| `.env` | Secrets and settings | **No** |

Security habit: check package names carefully (**typosquatting**), pin versions, and scan dependencies.

### 5.5 Typing

```python
def search(query: str, top_k: int = 5) -> list[dict[str, str]]: ...
user_id: int | None = None        # "int or nothing"
```

Hints help your editor and tools such as `mypy` or `pyright`. **Python does not enforce them at runtime.** The last line of the OOP example proved it. A static check catches it before running:

```bash
uv run --with mypy mypy code/ch01/oop_errors_typing.py
```

## 6. Java comparison

| Java | Python | Note |
|---|---|---|
| `String name = "x";` | `name = "x"` | No declaration |
| `ArrayList`, `HashMap`, `HashSet` | `list`, `dict`, `set` | Built in |
| `record` | `@dataclass(frozen=True)` | |
| `interface` | `ABC` or `Protocol` | `Protocol` needs no `implements` |
| `static` method | `@staticmethod`, or just a module function | Prefer the function |
| `private` | `_name` | Convention only |
| `null` / `Optional` | `None` / `X \| None` | |
| Streams | Comprehensions, generators | |
| try-with-resources | `with` | |
| Maven / Gradle | uv or pip | `pyproject.toml` is like `pom.xml` |
| `~/.m2` shared cache | `.venv` per project (uv also caches globally) | |
| `CompletableFuture`, virtual threads | `asyncio` | Python async is **explicit**: `await` marks every pause. Java virtual threads look like blocking code. |
| Compiler errors | Runtime errors | Tests and a type checker replace the compiler |
| Method overloading | Default and keyword arguments | A second `def` with the same name **replaces** the first |

## 7. Common mistakes, debugging, trade-offs

| Mistake | Symptom | Fix |
|---|---|---|
| Mutable default argument | Data leaks between calls | Use `None` |
| Naming your file `openai.py` or `json.py` | Strange `ImportError` | Rename it |
| Installing into system Python | "Works on my machine" | Always use a venv |
| `float` for money | `0.1 + 0.2 != 0.3` | Integer paise, or `decimal.Decimal` |
| Forgetting `await` | "coroutine was never awaited" | Add `await` |
| Blocking call in async code | Whole service freezes | Async client or `to_thread` |
| Late-binding closures `[lambda: i for i in range(3)]` | All return 2 | `lambda i=i: i` |

**Debugging:** read the traceback **from the bottom**. Add `breakpoint()` to pause, then `p variable`, `n` (next), `c` (continue). Use `logging`, not `print`, in services.

**Trade-offs**

| Choice | Gain | Cost |
|---|---|---|
| Python | Fast to write, rich AI libraries | Slower CPU, errors found later |
| `async` | Many concurrent waits, low memory | Harder debugging; every layer must be async |
| Threads | Works with old blocking libraries | Memory, shared-state bugs |
| Keeping the customer's Java and calling a Python AI service | Uses each strength | Two deployments and a network hop |

## 8. Interview questions

### Basic
**Q. List vs tuple?** A list can change; a tuple cannot. Tuples can be dict keys if their items are hashable.

**Q. `is` vs `==`?** Identity vs equality.

**Q. What is a virtual environment?** An isolated interpreter and library folder for one project, so versions do not clash.

**Q. What do type hints do at runtime?** Nothing by themselves. Tools check them before running. Libraries such as Pydantic read them to validate.

### Medium
**Q. What is the GIL and when does it matter?** In standard CPython one thread executes bytecode at a time. It matters for CPU-bound threading. For I/O, threads or asyncio are fine. For CPU work use processes or native libraries such as NumPy.

**Q. Generator vs list?** A list holds everything in memory. A generator makes one item at a time and can be used only once.

**Q. What is a decorator?** A function that takes a function and returns a wrapped one. `@app.get` and `@property` are examples.

```python
import functools
def logged(fn):
    @functools.wraps(fn)               # keeps the original name and docstring
    def wrapper(*args, **kwargs):
        print("calling", fn.__name__)
        return fn(*args, **kwargs)
    return wrapper
```

**Q. `gather` vs `TaskGroup`?** Both run tasks concurrently. `TaskGroup` (3.11+) cancels the other tasks when one fails and waits for them, so nothing is left running.

### Scenario
**Q. Your script calls a customer's API for 10,000 records and gets HTTP 429.** (429 = too many requests.) Limit concurrency with a semaphore, respect the `Retry-After` header, use exponential backoff with jitter, save progress so a restart does not repeat work, and ask the customer for their documented limit. Code: [chapter 04](04-git-linux-testing-integrations.md).

**Q. Memory grows until your job dies on a 5 GB file.** You are probably loading it all. Stream line by line, process in batches, write results as you go.

**Q. An `async` API became slow for everyone after one change.** Look for a blocking call inside `async def`. `asyncio` debug mode (`PYTHONASYNCIODEBUG=1`) logs slow callbacks.

## 9. Hands-on task

Build `ticket_report.py`:

1. Read a CSV of made-up tickets (`id,title,severity,created_at`).
2. Parse rows into a `dataclass`. Raise your own `BadRowError` for bad rows, collect them, continue.
3. Print counts per severity with a dict comprehension.
4. Add an `async` function that "enriches" each ticket with `asyncio.sleep`, at most 5 at a time.
5. Add type hints. Run `mypy`. Write 3 `pytest` tests.

**Done when:** a bad row does not stop the run, and `mypy` and tests pass.

## Revision sheet

- Types: `int float bool str bytes None list tuple dict set`.
- Mutable: list, dict, set. Immutable: int, str, tuple.
- `def f(a, b=1, *args, c, **kwargs)`.
- Never a mutable default.
- Comprehension: `[x for x in xs if cond]`.
- `yield` → generator. `with` → cleanup.
- `try / except / else / finally`; `raise X from e`.
- OOP: `__init__`, `self`, `super()`, `@property`, `@classmethod`, `@staticmethod`, `ABC`, `Protocol`, `@dataclass`.
- `uv add`, `uv run`, `uv sync`; never commit `.venv` or `.env`.
- Hints are not enforced at runtime.
- `async def`, `await`, `gather`, `TaskGroup`, `Semaphore`, `timeout`; never block the loop.

## Key terms

| Term | Meaning |
|---|---|
| Interpreter | Program that runs Python code |
| REPL | Interactive prompt (`python`) |
| Module / package | A `.py` file / a folder of modules |
| PyPI | The public package index |
| Duck typing | Behaviour matters, not declared type |
| Coroutine | A function that can pause and resume |
| Event loop | Scheduler that runs coroutines |
| Decorator | A wrapper applied with `@` |
| Dunder | "Double underscore" method such as `__repr__` |
| GIL | Lock allowing one thread of bytecode at a time |
