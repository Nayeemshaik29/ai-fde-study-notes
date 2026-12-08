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
