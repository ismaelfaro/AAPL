"""Offline AAPL demo — no API key required.

Shows the three pillars of AAPL using the pure-Python interpreter:
  1. interconnecting agents with glyph operators,
  2. passing messages (with provenance) between them,
  3. validating the logic on the wire with guards and retry loops.

Run:  python examples/offline_demo.py
"""

from aapl import Interpreter, Message, Registry, parse
from aapl.ast_nodes import AgentRef, Pipe

reg = Registry()


# --- agents: the "verbs" --------------------------------------------------- #
@reg.agent("research")
def research(msg):
    topic = msg.content
    return {"topic": topic, "facts": [f"{topic} fact A", f"{topic} fact B"]}


@reg.agent("summarize")
def summarize(msg):
    return "SUMMARY: " + "; ".join(msg.content["facts"])


@reg.agent("critique")
def critique(msg):
    return "CRITIQUE: needs a source for " + msg.content["facts"][0]


@reg.agent("merge")
def merge(msg):
    # msg.content is the list of branch messages from the fan-out
    parts = [m.content for m in msg.content]
    return " || ".join(parts)


@reg.agent("factcheck")
def factcheck(msg):
    return msg.content + "  [checked]"


@reg.agent("publish")
def publish(msg):
    return "PUBLISHED >>> " + msg.content


# --- a validation predicate: logic passed between agents ------------------- #
@reg.predicate("mentions_source")
def mentions_source(msg):
    ok = "source" in msg.content.lower()
    return (ok, "no source mentioned")


reg.guard_defaults["factcheck"] = "mentions_source"


def main():
    program = "research ▷ (summarize ∥ critique) / merge ▷ factcheck? ▷ publish"
    print("AAPL program:\n  ", program, "\n")

    ast = parse(program)
    print("Parsed AST:\n  ", ast.pretty(), "\n")

    out = Interpreter(reg).run(ast, Message(content="quantum computing"))
    print("Result message:")
    print("  content :", out.content)
    print("  valid   :", out.valid, "" if out.valid else f"({out.reason})")
    print("  trail   :", " ▷ ".join(out.trail))

    # ------------------------------------------------------------------ #
    print("\n--- validated retry loop ---")
    attempts = {"n": 0}

    @reg.agent("draft")
    def draft(msg):
        attempts["n"] += 1
        return {"text": "draft", "score": round(attempts["n"] * 0.35, 2)}

    @reg.predicate("good_enough")
    def good_enough(msg):
        return (msg.content["score"] >= 0.8, f"score {msg.content['score']} < 0.8")

    @reg.agent("ship")
    def ship(msg):
        return f"SHIPPED (score={msg.content['score']})"

    loop = parse("draft⍣6")
    loop.until = "good_enough"
    pipeline = Pipe(loop, AgentRef("ship"))
    result = Interpreter(reg).run(pipeline, Message(content=None))
    print("  took", attempts["n"], "drafts ->", result.content)


if __name__ == "__main__":
    main()
