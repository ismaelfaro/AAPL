"""The AAPL message — the uniform datum that flows between agents.

This is AAPL's analogue of APL's array: every operator consumes and produces
``Message`` objects (or lists of them, for ``each``/``reduce``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class Message:
    content: Any                                    # the payload
    trail: List[str] = field(default_factory=list)  # provenance: agents touched
    valid: bool = True                              # flipped False by a guard
    reason: str = ""                                # why a guard failed
    meta: Dict[str, Any] = field(default_factory=dict)

    def touched_by(self, agent: str) -> "Message":
        """Return a copy whose provenance records ``agent``."""
        return Message(
            content=self.content,
            trail=self.trail + [agent],
            valid=self.valid,
            reason=self.reason,
            meta=dict(self.meta),
        )

    def with_content(self, content: Any, agent: str | None = None) -> "Message":
        m = self.touched_by(agent) if agent else Message(
            content=self.content, trail=list(self.trail), valid=self.valid,
            reason=self.reason, meta=dict(self.meta),
        )
        m.content = content
        return m

    def fail(self, reason: str) -> "Message":
        m = self.with_content(self.content)
        m.valid = False
        m.reason = reason
        return m

    def __repr__(self) -> str:  # pragma: no cover - debug only
        flag = "" if self.valid else f" ✗({self.reason})"
        return f"Message({self.content!r} via {'>'.join(self.trail)}{flag})"
