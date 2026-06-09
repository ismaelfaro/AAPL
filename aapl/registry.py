"""Registries that bind AAPL names to behaviour.

An AAPL *expression* only references agents/predicates by name. The registry is
where those names are bound to actual implementations:

- For the **offline runtime**, an agent is a Python callable ``Message -> Any``
  and a predicate is ``Message -> (bool, reason)``.
- For the **ADK bridge**, an agent name binds to an ``LlmAgent`` spec.

Keeping bindings in a registry (rather than the AST) means the *same* parsed
program can be executed offline for testing and against real LLMs in production.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, Optional, Tuple

from .message import Message

# An offline agent transforms the payload. It may return a bare value (wrapped
# into the message automatically) or a full Message.
AgentFn = Callable[[Message], object]

# A predicate validates a message: returns (ok, reason).
Predicate = Callable[[Message], Tuple[bool, str]]


@dataclass
class Registry:
    agents: Dict[str, AgentFn] = field(default_factory=dict)
    predicates: Dict[str, Predicate] = field(default_factory=dict)
    # Optional default predicate attached to a guard when the AAPL text used a
    # bare ``agent?`` with no explicitly named predicate.
    guard_defaults: Dict[str, str] = field(default_factory=dict)

    # -- registration ------------------------------------------------------ #
    def agent(self, name: str):
        """Decorator: register an offline agent implementation."""
        def deco(fn: AgentFn) -> AgentFn:
            self.agents[name] = fn
            return fn
        return deco

    def predicate(self, name: str):
        """Decorator: register a validation predicate."""
        def deco(fn: Predicate) -> Predicate:
            self.predicates[name] = fn
            return fn
        return deco

    def add_agent(self, name: str, fn: AgentFn) -> None:
        self.agents[name] = fn

    def add_predicate(self, name: str, fn: Predicate) -> None:
        self.predicates[name] = fn

    # -- lookup ------------------------------------------------------------ #
    def get_agent(self, name: str) -> AgentFn:
        if name not in self.agents:
            raise KeyError(f"No agent registered for {name!r}")
        return self.agents[name]

    def get_predicate(self, name: str) -> Optional[Predicate]:
        return self.predicates.get(name)
