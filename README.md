# AAPL — Agentic APL

> A terse, **APL-inspired glyph notation** for interconnecting AI agents, passing
> messages between them, and validating the logic on the wire — with a
> pure-Python interpreter for testing and a **Google ADK** back-end for real
> multi-agent execution.

[APL](https://en.wikipedia.org/wiki/APL_(programming_language)) showed that a
handful of composable symbolic operators over uniform arrays can express huge
computations in one line. **AAPL** reuses that idea for *agentic coworkers*: the
"arrays" are streams of **messages** and the "functions" are autonomous
**agents**. A whole multi-agent workflow becomes a single expression:

```
research ▷ (summarize ∥ critique) / merge ▷ factcheck? ▷ publish
```

*Run `research`; fan its output out to `summarize` and `critique` in parallel;
reduce both into one message with `merge`; pass it through the `factcheck`
**validation guard**; then `publish`.*

See **[PLAN.md](./PLAN.md)** for the full design, rationale, and roadmap.

## The notation

| Glyph | ASCII | Name | Meaning |
|-------|-------|------|---------|
| `▷` | `>>` | pipe    | send left agent's output into the right agent |
| `∥` | `\|\|` | fan-out | broadcast one message to N agents in parallel |
| `/` | `/`  | reduce  | gather N messages into one via an aggregator |
| `¨` | `..` | each    | map an agent over every element of a list message |
| `⍣` | `**` | iterate | loop an agent until a predicate (or N times) |
| `?` | `?`  | guard   | validate a message; mark invalid / route on failure |
| `→` | `->` | route   | conditional hand-off to a named agent |

Glyph and ASCII forms parse identically:
`research ▷ a?`  ≡  `research >> a?`.

## Install

```bash
pip install -r requirements.txt   # google-adk + pytest
# core AAPL itself has zero runtime dependencies
```

## Quick start (offline, no API key)

```python
from aapl import parse, Registry, Interpreter, Message

reg = Registry()

@reg.agent("research")
def research(msg):
    return {"topic": msg.content, "facts": ["a", "b"]}

@reg.agent("summarize")
def summarize(msg):
    return "summary of " + msg.content["topic"]

ast = parse("research ▷ summarize")
out = Interpreter(reg).run(ast, Message(content="tides"))
print(out.content)          # summary of tides
print(out.trail)            # ['research', 'summarize']  (provenance)
```

### Validating logic between agents

A **guard** (`agent?`) attaches a predicate that the message must satisfy before
flowing on — the contract between two coworkers. On failure the message is marked
invalid and can be **routed** to a remediator (`agent? → fix`) or retried in an
**iterate** loop (`draft⍣5`).

```python
@reg.predicate("nonempty")
def nonempty(msg):
    return (bool(msg.content), "answer was empty")

reg.guard_defaults["answer"] = "nonempty"
parse("answer? → fix")      # validate; if empty, hand off to `fix`
```

## Google ADK back-end

The same parsed expression compiles to a real `google.adk` agent tree
(`SequentialAgent` / `ParallelAgent` / `LoopAgent` / `LlmAgent`), with messages
passed through ADK session state:

```bash
PYTHONPATH=. python examples/adk_demo.py --dry-run      # print the agent tree
export GOOGLE_API_KEY=...                                # https://aistudio.google.com/apikey
PYTHONPATH=. python examples/adk_demo.py --topic "tidal energy"
```

`--dry-run` compiles and prints the topology without any model call:

```
- seq_0 [SequentialAgent]
  - researcher [LlmAgent]
  - reduce [SequentialAgent]
    - par [ParallelAgent]
      - summarizer [LlmAgent]
      - critic [LlmAgent]
    - guard [SequentialAgent]
      - merger [LlmAgent]
      - critic [LlmAgent]   <- validation guard
  - publisher [LlmAgent]
```

## CLI

```bash
PYTHONPATH=. python -m aapl "research >> (a || b) / merge >> check?"
PYTHONPATH=. python -m aapl --ascii "research ▷ a?"
```

## Tests

```bash
python -m pytest -q     # 26 offline tests: parser, runtime, validation
```

The offline interpreter is fully deterministic and needs no API key, so message
passing and validation semantics are covered in CI without model calls.

## Layout

```
aapl/
  glyphs.py       glyph + ASCII operator table and precedence
  ast_nodes.py    back-end-agnostic AST
  parser.py       tokenizer + precedence-climbing parser
  message.py      the Message datum (content + provenance + validity)
  registry.py     binds agent/predicate names to implementations
  runtime.py      offline pure-Python interpreter
  adk_bridge.py   compile AST -> Google ADK agent tree
  cli.py          `python -m aapl`
examples/         offline_demo.py, adk_demo.py
tests/            parser / runtime / validation
PLAN.md           design document & roadmap
```

## License

MIT
