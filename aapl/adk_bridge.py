"""Compile an AAPL AST into a Google ADK agent tree.

This is the "production" back-end: the same parsed AAPL expression that the
offline runtime executes with Python callables is here compiled into real
``google.adk`` agents that talk to Gemini and pass messages through ADK session
state.

Glyph -> ADK construct:
    a ▷ b      -> SequentialAgent([a, b])
    a ∥ b      -> ParallelAgent([a, b])
    src / m    -> SequentialAgent([ParallelAgent(branches), reducer m])
    a⍣N        -> LoopAgent([a], max_iterations=N)
    a?         -> SequentialAgent([a, critic]) where critic is an LlmAgent that
                  validates a's output (logic validation between agents)

Messages flow through ADK session ``state``: each leaf agent writes to an
``output_key`` and downstream agents read prior keys via their instruction.

Requires ``google-adk`` and a configured model (e.g. GOOGLE_API_KEY for Gemini).
The compiler itself imports ADK lazily so the rest of the package works without
a model configured.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Dict, Optional

from . import ast_nodes as A


@dataclass
class AgentSpec:
    """A declarative description of an LLM agent, model-library agnostic."""

    name: str
    instruction: str
    description: str = ""
    model: str = "gemini-2.0-flash"
    # For guards: an instruction the critic uses to validate the wrapped agent.
    output_key: Optional[str] = None


@dataclass
class AdkRegistry:
    """Binds AAPL agent names to :class:`AgentSpec`s and predicate instructions."""

    specs: Dict[str, AgentSpec] = field(default_factory=dict)
    # predicate name -> natural-language validation instruction for a critic
    predicate_instructions: Dict[str, str] = field(default_factory=dict)
    guard_defaults: Dict[str, str] = field(default_factory=dict)
    default_model: str = "gemini-2.0-flash"

    def define(self, name: str, instruction: str, **kw) -> AgentSpec:
        spec = AgentSpec(name=name, instruction=instruction,
                         model=kw.pop("model", self.default_model), **kw)
        self.specs[name] = spec
        return spec

    def predicate(self, name: str, instruction: str) -> None:
        self.predicate_instructions[name] = instruction


class AdkCompiler:
    """Walk an AAPL AST and build a tree of google.adk agents."""

    def __init__(self, registry: AdkRegistry):
        self.reg = registry
        self._counter = itertools.count()
        # lazy import so importing aapl never hard-requires google-adk
        from google.adk.agents import (  # noqa: F401
            LlmAgent, SequentialAgent, ParallelAgent, LoopAgent,
        )
        self._LlmAgent = LlmAgent
        self._SequentialAgent = SequentialAgent
        self._ParallelAgent = ParallelAgent
        self._LoopAgent = LoopAgent

    def _uid(self, base: str) -> str:
        return f"{base}_{next(self._counter)}"

    def compile(self, node: A.Node):
        return self._build(node)

    # ------------------------------------------------------------------ #
    def _leaf(self, name: str):
        spec = self.reg.specs.get(name)
        if spec is None:
            raise KeyError(f"No ADK AgentSpec defined for agent {name!r}")
        return self._LlmAgent(
            name=spec.name,
            model=spec.model,
            description=spec.description or spec.name,
            instruction=spec.instruction,
            output_key=spec.output_key or f"{spec.name}_out",
        )

    def _build(self, node: A.Node):
        if isinstance(node, A.AgentRef):
            return self._leaf(node.name)

        if isinstance(node, A.Pipe):
            return self._SequentialAgent(
                name=self._uid("seq"),
                sub_agents=[self._build(node.left), self._build(node.right)],
            )

        if isinstance(node, A.Fanout):
            return self._ParallelAgent(
                name=self._uid("par"),
                sub_agents=[self._build(b) for b in node.branches],
            )

        if isinstance(node, A.Reduce):
            source = self._build(node.source)
            reducer = self._build(node.reducer)
            return self._SequentialAgent(
                name=self._uid("reduce"), sub_agents=[source, reducer]
            )

        if isinstance(node, A.Iterate):
            return self._LoopAgent(
                name=self._uid("loop"),
                sub_agents=[self._build(node.agent)],
                max_iterations=node.max_iters,
            )

        if isinstance(node, A.Guard):
            inner = self._build(node.agent)
            critic = self._build_critic(node)
            subs = [inner, critic]
            if node.on_fail is not None:
                subs.append(self._build(node.on_fail))
            return self._SequentialAgent(name=self._uid("guard"), sub_agents=subs)

        if isinstance(node, A.Each):
            # ADK has no native "each"; we approximate as the inner agent and let
            # its instruction handle list inputs. Documented limitation.
            return self._build(node.agent)

        if isinstance(node, A.Route):
            return self._SequentialAgent(
                name=self._uid("route"),
                sub_agents=[self._build(node.source), self._build(node.target)],
            )

        raise TypeError(f"Cannot compile node {node!r}")

    def _build_critic(self, node: A.Guard):
        pred_name = node.predicate
        if pred_name is None and isinstance(node.agent, A.AgentRef):
            pred_name = self.reg.guard_defaults.get(node.agent.name)
        instruction = self.reg.predicate_instructions.get(
            pred_name,
            "You are a validation critic. Inspect the previous agent's output in "
            "session state. Reply with a JSON object "
            '{"valid": true|false, "reason": "..."}.',
        )
        return self._LlmAgent(
            name=self._uid("critic"),
            model=self.reg.default_model,
            description="Validation guard",
            instruction=instruction,
            output_key=self._uid("verdict"),
        )


def compile_to_adk(node: A.Node, registry: AdkRegistry):
    """Compile an AAPL AST into a root google.adk agent."""
    return AdkCompiler(registry).compile(node)
