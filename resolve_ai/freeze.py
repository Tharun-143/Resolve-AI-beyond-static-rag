"""Explicit reviewer approval for a proposed chronological split."""

from __future__ import annotations

from datetime import datetime, timezone

from .experiments import validate_split


def freeze_proposal(proposal: dict, labels: list[str], reviewer: str,
                    approval_note: str) -> dict:
    if proposal.get("status") != "READY_FOR_REVIEW":
        raise ValueError("Only a review-ready split proposal may be frozen")
    reviewer = reviewer.strip()
    approval_note = approval_note.strip()
    if not reviewer or not approval_note or any(x in reviewer for x in "\r\n,;\t"):
        raise ValueError("Reviewer code and approval note are required")
    validate_split(proposal, labels)
    frozen = {**proposal, "status": "FROZEN",
              "approved_by": reviewer,
              "approval_note": approval_note,
              "approved_at_utc": datetime.now(timezone.utc).isoformat()}
    return frozen
