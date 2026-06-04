"""
Channel — abstract base for all delivery channels.

Every channel receives an AlertMatch and is responsible for formatting
and dispatching its own payload.  Channels must never block the fan-out
loop — raise on unrecoverable config errors, return None on transient
send failures (the fan-out layer logs and continues).
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import AlertMatch


class Channel(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    async def send(self, match: AlertMatch) -> None:
        """Deliver the alert.  Should not raise on transient errors."""
