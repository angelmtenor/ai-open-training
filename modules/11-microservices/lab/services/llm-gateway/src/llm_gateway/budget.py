"""A daily token budget per client: crm-api, rag, the chat app… each has its own.

In memory, so it resets when the service restarts. Good enough on one machine; with several
replicas the counters move to a shared store (Redis, Postgres) — the logic stays the same.
"""

from __future__ import annotations

import threading
from collections import defaultdict
from collections.abc import Callable
from datetime import UTC, date, datetime


def today_utc() -> date:
    """Budgets reset at midnight UTC."""
    return datetime.now(UTC).date()


class TokenBudget:
    """Count each client's tokens per day; refuse new calls once the budget is spent."""

    def __init__(self, daily_limit: int, today: Callable[[], date] = today_utc) -> None:
        """`today` is injectable so tests can move the clock."""
        self.daily_limit, self.today = daily_limit, today
        self.used: dict[tuple[date, str], int] = defaultdict(int)
        self._lock = threading.Lock()

    def remaining(self, client: str) -> int:
        """Tokens this client may still use today (never below 0)."""
        return max(0, self.daily_limit - self.used.get((self.today(), client), 0))

    def add(self, client: str, tokens: int) -> None:
        """Record the tokens of a finished call. A call can overshoot by its own size, never more."""
        with self._lock:
            self.used[(self.today(), client)] += tokens

    def report(self) -> dict[str, int]:
        """Today's tokens per client."""
        day = self.today()
        return {client: n for (d, client), n in sorted(self.used.items()) if d == day}
