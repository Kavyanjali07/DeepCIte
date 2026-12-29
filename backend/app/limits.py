"""In-memory protection for one server process. Counters reset when it restarts."""

import asyncio
import time
from collections import defaultdict, deque


class LimitReached(Exception):
    def __init__(self, message: str, retry_after: int) -> None:
        super().__init__(message)
        self.retry_after = max(1, retry_after)


class RunQuota:
    def __init__(self, per_ip_hour: int, per_day: int) -> None:
        self.per_ip_hour, self.per_day = per_ip_hour, per_day
        self.by_ip: dict[str, deque[float]] = defaultdict(deque)
        self.all_runs: deque[float] = deque()

    def take(self, ip: str, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        while self.all_runs and now - self.all_runs[0] >= 86400:
            self.all_runs.popleft()
        for known in list(self.by_ip):
            while self.by_ip[known] and now - self.by_ip[known][0] >= 3600:
                self.by_ip[known].popleft()
            if not self.by_ip[known]:
                del self.by_ip[known]
        mine = self.by_ip.get(ip, ())
        if len(mine) >= self.per_ip_hour:
            raise LimitReached("You have reached the hourly limit.", int(mine[0] + 3600 - now) + 1)
        if len(self.all_runs) >= self.per_day:
            wait = int(self.all_runs[0] + 86400 - now) + 1 if self.all_runs else 86400
            raise LimitReached("This demo has reached its daily limit.", wait)
        self.by_ip[ip].append(now)
        self.all_runs.append(now)


class Ticket:
    def __init__(self, gate: "RunGate") -> None:
        self.gate = gate
        self.moved = asyncio.Event()

    @property
    def position(self) -> int:
        """0 means it may run. 1 means next in line."""
        return max(0, self.gate.tickets.index(self) - self.gate.active + 1)

    def release(self) -> None:
        if self in self.gate.tickets:
            self.gate.tickets.remove(self)
            for ticket in self.gate.tickets:
                ticket.moved.set()


class RunGate:
    """Lets a few runs work at once and a few more wait in order."""

    def __init__(self, active: int, waiting: int) -> None:
        self.active, self.waiting = active, waiting
        self.tickets: list[Ticket] = []

    def enter(self) -> Ticket:
        if len(self.tickets) >= self.active + self.waiting:
            raise LimitReached("The queue is full. Try again soon.", 60)
        ticket = Ticket(self)
        self.tickets.append(ticket)
        return ticket
