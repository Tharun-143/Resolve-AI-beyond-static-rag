"""Local, auditable fallback controller; no automatic model promotion."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Callable


class State(str, Enum):
    HEALTHY = "healthy"
    WARNING = "warning"
    DEGRADED = "degraded"
    CANDIDATE_VALIDATION = "candidate_validation"
    MONITORING = "monitoring"
    NEEDS_HUMAN_REVIEW = "needs_human_review"


@dataclass
class RecoveryController:
    active_version: str
    state: State = State.HEALTHY
    events: list[dict] = field(default_factory=list)

    def _event(self, action: str, **details) -> dict:
        record = {"at_utc": datetime.now(timezone.utc).isoformat(), "state": self.state.value,
                  "action": action, "active_version": self.active_version, **details}
        self.events.append(record)
        return record

    def warn(self, reason: str) -> dict:
        if self.state not in {State.HEALTHY, State.MONITORING}:
            raise ValueError("Warning allowed only from healthy or monitoring")
        self.state = State.WARNING
        return self._event("warn", reason=reason)

    def degrade(self, reason: str) -> dict:
        if self.state != State.WARNING:
            raise ValueError("Degrade requires warning")
        self.state = State.DEGRADED
        return self._event("degrade", reason=reason)

    def try_fallback(self, fallback_version: str, validate: Callable[[str], bool]) -> dict:
        if self.state != State.DEGRADED:
            raise ValueError("Fallback requires degraded state")
        self.state = State.CANDIDATE_VALIDATION
        self._event("validate_fallback", candidate=fallback_version)
        if not validate(fallback_version):
            self.state = State.NEEDS_HUMAN_REVIEW
            return self._event("fallback_rejected", candidate=fallback_version)
        previous = self.active_version
        self.active_version = fallback_version
        self.state = State.MONITORING
        return self._event("fallback_activated", previous_version=previous)

    def rollback(self, previous_version: str, validate: Callable[[str], bool]) -> dict:
        if self.state not in {State.DEGRADED, State.MONITORING, State.NEEDS_HUMAN_REVIEW}:
            raise ValueError("Rollback requires a degraded or monitored state")
        if not validate(previous_version):
            self.state = State.NEEDS_HUMAN_REVIEW
            return self._event("rollback_rejected", candidate=previous_version)
        replaced = self.active_version
        self.active_version = previous_version
        self.state = State.MONITORING
        return self._event("rollback_activated", replaced_version=replaced)
