"""Code under test."""
from typing import Protocol


class RateProvider(Protocol):
    def usd_to_inr(self) -> float: ...


def quote_inr(usd_cents: int, provider: RateProvider) -> int:
    if usd_cents < 0:
        raise ValueError("amount cannot be negative")
    return round(usd_cents * provider.usd_to_inr())      # result in paise
