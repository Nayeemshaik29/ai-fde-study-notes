"""Business rules in plain code. No AI here. The API, the agent and Project 3 all call this."""
import datetime as dt
import sqlite3

from support.db import Database

RETURN_WINDOW_DAYS = 7


class Refused(Exception):
    """A business rule said no. The message is safe to show to the customer."""


def rupees(paise: int) -> str:
    return f"INR {paise // 100}.{paise % 100:02d}"


class SupportService:
    def __init__(self, db: Database, today=dt.date.today):
        self.db, self.today = db, today

    def _own_order(self, db, customer_id: str, order_id: str):
        row = db.execute("SELECT * FROM orders WHERE id = ? AND customer_id = ?",
                         (order_id.strip().upper(), customer_id)).fetchone()
        if row is None:                      # same message for "not yours" and "does not exist"
            raise Refused("No order with that number was found on your account.")
        return row

    def get_order(self, customer_id: str, order_id: str) -> dict:
        with self.db.connect() as db:
            order = self._own_order(db, customer_id, order_id)
        return {"order_id": order["id"], "item": order["item"], "amount": rupees(order["amount_paise"]),
                "status": order["status"], "delivered_on": order["delivered_on"]}

    def request_refund(self, customer_id: str, order_id: str, reason: str) -> dict:
        """Creates a PENDING request. The amount comes from the order, never from the caller."""
        with self.db.connect() as db:
            order = self._own_order(db, customer_id, order_id)
            if order["status"] != "delivered":
                raise Refused("A refund can be requested only after delivery.")
            age = (self.today() - dt.date.fromisoformat(order["delivered_on"])).days
            if age > RETURN_WINDOW_DAYS:
                raise Refused(f"The {RETURN_WINDOW_DAYS}-day return window has passed.")
            try:
                refund_id = db.execute(
                    "INSERT INTO refunds (order_id, customer_id, amount_paise, reason) VALUES (?,?,?,?)",
                    (order["id"], customer_id, order["amount_paise"], reason[:300])).lastrowid
                created = True
            except sqlite3.IntegrityError:   # UNIQUE(order_id): a retry cannot make a second refund
                refund_id = db.execute("SELECT id FROM refunds WHERE order_id = ?", (order["id"],)).fetchone()["id"]
                created = False
            status = db.execute("SELECT status FROM refunds WHERE id = ?", (refund_id,)).fetchone()["status"]
        return {"refund_id": refund_id, "order_id": order["id"], "amount": rupees(order["amount_paise"]),
                "status": status, "created": created}

    def create_ticket(self, customer_id: str, summary: str) -> dict:
        with self.db.connect() as db:
            ticket_id = db.execute("INSERT INTO tickets (customer_id, summary) VALUES (?,?)",
                                   (customer_id, summary[:500])).lastrowid
        return {"ticket_id": ticket_id}

    def pending_refunds(self) -> list[dict]:
        with self.db.connect() as db:
            return [dict(r) for r in db.execute("SELECT * FROM refunds WHERE status = 'pending' ORDER BY id")]

    def decide_refund(self, supervisor_id: str, refund_id: int, approve: bool) -> dict:
        new_status = "approved" if approve else "rejected"
        with self.db.connect() as db:
            changed = db.execute("UPDATE refunds SET status = ?, decided_by = ? WHERE id = ? AND status = 'pending'",
                                 (new_status, supervisor_id, refund_id)).rowcount
        if not changed:                      # decided already, or no such request
            raise Refused("That request is not waiting for a decision.")
        return {"refund_id": refund_id, "status": new_status}   # a real system now calls the payment API
