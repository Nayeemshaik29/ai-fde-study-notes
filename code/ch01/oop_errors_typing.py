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
