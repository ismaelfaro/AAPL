"""AAPL — Agentic APL.

A terse, glyph-based notation for interconnecting AI agents, passing messages,
and validating the logic between them. Parses to a back-end-agnostic AST that
runs either in a pure-Python offline interpreter or compiles to Google ADK.

    from aapl import parse, Registry, Interpreter, Message

    reg = Registry()

    @reg.agent("shout")
    def shout(msg): return str(msg.content).upper()

    ast = parse("hello ▷ shout")   # (also accepts:  hello >> shout)
"""

from __future__ import annotations

from .ast_nodes import (
    AgentRef, Each, Fanout, Guard, Iterate, Node, Pipe, Reduce, Route,
)
from .message import Message
from .parser import ParseError, parse, tokenize
from .registry import Registry
from .runtime import Interpreter, run

__all__ = [
    "parse", "tokenize", "ParseError",
    "Message", "Registry", "Interpreter", "run",
    "Node", "AgentRef", "Pipe", "Fanout", "Reduce", "Each",
    "Iterate", "Guard", "Route",
]

__version__ = "0.1.0"


def compile_to_adk(node, registry):
    """Lazy re-export so importing aapl never hard-requires google-adk."""
    from .adk_bridge import compile_to_adk as _c
    return _c(node, registry)
