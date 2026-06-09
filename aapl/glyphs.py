"""AAPL glyphs and their ASCII fallbacks.

AAPL is APL-inspired: a tiny set of symbolic operators describes how messages
flow between agents. Each glyph has a Unicode form (the canonical notation) and
an ASCII digraph so the language is usable on any keyboard.
"""

from __future__ import annotations

# Canonical Unicode glyph  ->  token kind
PIPE = "▷"      # sequential: left output feeds right input
FANOUT = "∥"    # parallel fan-out: broadcast to several agents
REDUCE = "/"    # gather/aggregate several messages into one
EACH = "¨"      # map an agent over every element of a list message
ITERATE = "⍣"   # loop an agent until a predicate / N times (postfix)
GUARD = "?"     # validate a message against a predicate (postfix)
ROUTE = "→"     # conditional hand-off to a named agent

# ASCII digraph  ->  canonical glyph.  Longest digraphs first matters in the
# tokenizer; we sort by length there.
ASCII_TO_GLYPH = {
    ">>": PIPE,
    "||": FANOUT,
    "..": EACH,
    "**": ITERATE,
    "->": ROUTE,
    # single chars below double as their own glyphs
    "/": REDUCE,
    "?": GUARD,
}

GLYPH_TO_ASCII = {
    PIPE: ">>",
    FANOUT: "||",
    REDUCE: "/",
    EACH: "..",
    ITERATE: "**",
    GUARD: "?",
    ROUTE: "->",
}

# Operator categories used by the parser.
INFIX = {PIPE, FANOUT, REDUCE, ROUTE}
POSTFIX = {GUARD, ITERATE, EACH}

# Binding power (precedence). Higher binds tighter. Postfix ops bind tightest so
#   a ▷ b?    parses as   a ▷ (b?)
#   a ∥ b / c parses as   (a ∥ b) / c   (reduce looser than fan-out)
BINDING_POWER = {
    PIPE: 10,
    REDUCE: 20,
    FANOUT: 30,
    ROUTE: 40,
}
POSTFIX_POWER = 50

ALL_GLYPHS = set(GLYPH_TO_ASCII) | {PIPE, FANOUT, REDUCE, EACH, ITERATE, GUARD, ROUTE}
