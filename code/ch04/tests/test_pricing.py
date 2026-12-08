"""Run: cd code/ch04 && pytest -q"""
from unittest.mock import Mock

import pytest

from pricing import quote_inr


class FixedRate:                       # a fake: simple working stand-in
    def usd_to_inr(self) -> float:
        return 80.0


@pytest.fixture
def rate():
    return FixedRate()


@pytest.mark.parametrize("cents, paise", [(0, 0), (100, 8000), (1, 80)])
def test_quote(rate, cents, paise):                      # Arrange / Act / Assert
    assert quote_inr(cents, rate) == paise


def test_negative_amount_rejected(rate):
    with pytest.raises(ValueError, match="negative"):
        quote_inr(-1, rate)


def test_provider_is_called_once():
    provider = Mock()                  # a mock: records calls so we can check them
    provider.usd_to_inr.return_value = 80.0
    quote_inr(100, provider)
    provider.usd_to_inr.assert_called_once_with()
