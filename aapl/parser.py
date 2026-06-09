"""Tokenizer and recursive-descent parser for AAPL.

Accepts both the canonical glyph notation and the ASCII digraph fallback, e.g.::

    research ▷ (summarize ∥ critique) / merge ▷ factcheck?
    research >> (summarize || critique) / merge >> factcheck?

both parse to the same AST.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from . import glyphs as G
from .ast_nodes import (
    AgentRef,
    Each,
    Fanout,
    Guard,
    Iterate,
    Node,
    Pipe,
    Reduce,
    Route,
)


class ParseError(SyntaxError):
    pass


# --------------------------------------------------------------------------- #
# Tokenizer
# --------------------------------------------------------------------------- #
@dataclass
class Token:
    kind: str   # 'NAME', 'GLYPH', 'LPAREN', 'RPAREN', 'NUM'
    value: str
    pos: int


_NAME_CHARS = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.")
# '.' and '-' are part of names *except* when they form the digraphs '..' / '->'.

# ASCII digraphs sorted longest-first so '>>' wins over '>'.
_DIGRAPHS = sorted(G.ASCII_TO_GLYPH, key=len, reverse=True)


def tokenize(src: str) -> List[Token]:
    toks: List[Token] = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if c.isspace():
            i += 1
            continue
        if c == "(":
            toks.append(Token("LPAREN", c, i))
            i += 1
            continue
        if c == ")":
            toks.append(Token("RPAREN", c, i))
            i += 1
            continue
        # Unicode glyphs (single char)
        if c in G.ALL_GLYPHS:
            toks.append(Token("GLYPH", c, i))
            i += 1
            continue
        # ASCII digraphs
        matched = False
        for d in _DIGRAPHS:
            if src.startswith(d, i):
                toks.append(Token("GLYPH", G.ASCII_TO_GLYPH[d], i))
                i += len(d)
                matched = True
                break
        if matched:
            continue
        # bare names (identifiers).  Stop at glyph/paren/space.
        if c in _NAME_CHARS:
            j = i
            buf = []
            while j < n and src[j] in _NAME_CHARS:
                # Do not swallow a digraph that starts here (e.g. 'a..b').
                if any(src.startswith(d, j) for d in _DIGRAPHS):
                    break
                buf.append(src[j])
                j += 1
            name = "".join(buf)
            kind = "NUM" if name.isdigit() else "NAME"
            toks.append(Token(kind, name, i))
            i = j
            continue
        raise ParseError(f"Unexpected character {c!r} at position {i}")
    return toks


# --------------------------------------------------------------------------- #
# Parser (precedence-climbing / Pratt)
# --------------------------------------------------------------------------- #
class Parser:
    def __init__(self, tokens: List[Token]):
        self.toks = tokens
        self.i = 0

    # -- token helpers ----------------------------------------------------- #
    def peek(self) -> Optional[Token]:
        return self.toks[self.i] if self.i < len(self.toks) else None

    def advance(self) -> Token:
        t = self.toks[self.i]
        self.i += 1
        return t

    def expect(self, kind: str) -> Token:
        t = self.peek()
        if t is None or t.kind != kind:
            raise ParseError(f"Expected {kind}, got {t!r}")
        return self.advance()

    # -- grammar ----------------------------------------------------------- #
    def parse(self) -> Node:
        if not self.toks:
            raise ParseError("Empty expression")
        node = self.parse_expr(0)
        if self.peek() is not None:
            raise ParseError(f"Unexpected trailing token {self.peek()!r}")
        return node

    def parse_expr(self, min_bp: int) -> Node:
        left = self.parse_postfix()
        while True:
            t = self.peek()
            if t is None or t.kind != "GLYPH" or t.value not in G.INFIX:
                break
            bp = G.BINDING_POWER[t.value]
            if bp < min_bp:
                break
            op = self.advance().value
            right = self.parse_expr(bp + 1)
            left = self._make_infix(op, left, right)
        return left

    def parse_postfix(self) -> Node:
        node = self.parse_atom()
        while True:
            t = self.peek()
            if t is None or t.kind != "GLYPH" or t.value not in G.POSTFIX:
                break
            op = self.advance().value
            if op == G.GUARD:
                node = Guard(agent=node, predicate=None)
                # optional inline failure route:  agent? → remediator
                nxt = self.peek()
                if nxt and nxt.kind == "GLYPH" and nxt.value == G.ROUTE:
                    self.advance()
                    node.on_fail = self.parse_postfix()
            elif op == G.ITERATE:
                max_iters = 3
                nxt = self.peek()
                if nxt and nxt.kind == "NUM":
                    max_iters = int(self.advance().value)
                node = Iterate(agent=node, max_iters=max_iters)
            elif op == G.EACH:
                node = Each(agent=node)
        return node

    def parse_atom(self) -> Node:
        t = self.peek()
        if t is None:
            raise ParseError("Unexpected end of input")
        if t.kind == "LPAREN":
            self.advance()
            node = self.parse_expr(0)
            self.expect("RPAREN")
            return node
        if t.kind == "NAME":
            self.advance()
            return AgentRef(t.value)
        raise ParseError(f"Unexpected token {t!r}")

    def _make_infix(self, op: str, left: Node, right: Node) -> Node:
        if op == G.PIPE:
            return Pipe(left, right)
        if op == G.FANOUT:
            branches = []
            for part in (left, right):
                if isinstance(part, Fanout):
                    branches.extend(part.branches)
                else:
                    branches.append(part)
            return Fanout(branches)
        if op == G.REDUCE:
            return Reduce(source=left, reducer=right)
        if op == G.ROUTE:
            return Route(source=left, target=right)
        raise ParseError(f"Unknown infix operator {op!r}")


def parse(src: str) -> Node:
    """Parse an AAPL source string into an AST."""
    return Parser(tokenize(src)).parse()
