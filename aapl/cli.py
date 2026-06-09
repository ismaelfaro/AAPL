"""AAPL command-line tool.

    python -m aapl "research >> (a || b) / merge"        # parse & show AST
    python -m aapl --ascii "a ▷ b?"                       # echo as ASCII
"""

from __future__ import annotations

import argparse

from . import parse
from .glyphs import GLYPH_TO_ASCII


def to_ascii(text: str) -> str:
    for glyph, ascii_ in GLYPH_TO_ASCII.items():
        text = text.replace(glyph, ascii_)
    return text


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="aapl", description="Parse AAPL expressions")
    ap.add_argument("expr", help="an AAPL expression (glyph or ASCII)")
    ap.add_argument("--ascii", action="store_true",
                    help="print the expression using ASCII digraphs")
    args = ap.parse_args(argv)

    ast = parse(args.expr)
    print("expr :", to_ascii(args.expr) if args.ascii else args.expr)
    print("ast  :", ast.pretty())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
