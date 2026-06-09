"""AST node types for AAPL expressions.

The parser produces a tree of these nodes; both the offline ``runtime`` and the
``adk_bridge`` consume the same tree. Keeping the AST back-end agnostic is what
lets us test the message-passing semantics offline and still compile to Google
ADK for real LLM agents.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


class Node:
    """Base class for every AAPL AST node."""

    def pretty(self) -> str:  # pragma: no cover - convenience only
        return repr(self)


@dataclass
class AgentRef(Node):
    """A reference to a named agent, e.g. ``research``."""

    name: str

    def pretty(self) -> str:
        return self.name


@dataclass
class Pipe(Node):
    """``left ▷ right`` — sequential composition."""

    left: Node
    right: Node

    def pretty(self) -> str:
        return f"({self.left.pretty()} ▷ {self.right.pretty()})"


@dataclass
class Fanout(Node):
    """``a ∥ b ∥ ...`` — parallel broadcast to several branches."""

    branches: List[Node]

    def pretty(self) -> str:
        return "(" + " ∥ ".join(b.pretty() for b in self.branches) + ")"


@dataclass
class Reduce(Node):
    """``source / reducer`` — gather the messages from ``source`` (usually a
    Fanout) into a single message using ``reducer``."""

    source: Node
    reducer: Node

    def pretty(self) -> str:
        return f"({self.source.pretty()} / {self.reducer.pretty()})"


@dataclass
class Each(Node):
    """``agent¨`` — map ``agent`` over every element of a list message."""

    agent: Node

    def pretty(self) -> str:
        return f"{self.agent.pretty()}¨"


@dataclass
class Iterate(Node):
    """``agent⍣`` — loop ``agent`` until ``until`` predicate holds or
    ``max_iters`` is reached."""

    agent: Node
    max_iters: int = 3
    until: Optional[str] = None  # name of a registered predicate

    def pretty(self) -> str:
        return f"{self.agent.pretty()}⍣{self.max_iters}"


@dataclass
class Guard(Node):
    """``agent?`` — validate the agent's output against ``predicate``; on failure
    mark the message invalid and optionally route to ``on_fail``."""

    agent: Node
    predicate: Optional[str] = None      # name of a registered predicate
    on_fail: Optional[Node] = None       # set when followed by `→ remediator`

    def pretty(self) -> str:
        tail = f" → {self.on_fail.pretty()}" if self.on_fail else ""
        return f"{self.agent.pretty()}?{tail}"


@dataclass
class Route(Node):
    """``cond → target`` — conditional hand-off (used standalone or as a guard's
    failure branch)."""

    source: Node
    target: Node

    def pretty(self) -> str:
        return f"({self.source.pretty()} → {self.target.pretty()})"
