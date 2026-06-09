# AAPL — Agentic APL

> A terse, glyph-based notation for **interconnecting AI agents**, passing
> messages between them, and validating the logic that flows along the wires —
> compiled to and tested with **Google ADK**.

## 1. Motivation

[APL](https://en.wikipedia.org/wiki/APL_(programming_language)) demonstrated
that a small set of composable, symbolic **operators** acting on **arrays** can
express remarkably complex computation in a single line. APL's power comes from
three ideas:

1. **Primitive functions** (verbs) that do one thing well.
2. **Operators** (adverbs/conjunctions) that *combine* functions — `reduce`,
   `each`, `compose`, `outer product`.
3. **Uniform data** (arrays) flowing through the expression.

AAPL ("Agentic APL") asks: *what if the "arrays" are streams of messages and
the "functions" are autonomous AI agents?* Then a multi-agent workflow — research,
fan-out to specialists, gather, validate, retry — becomes a single composable
expression instead of hundreds of lines of orchestration glue.

AAPL is therefore a **coordination language for agentic coworkers**:

- Agents are the *verbs*.
- Glyph **operators** describe *how messages flow* between agents (sequential,
  parallel fan-out, reduce/gather, map/each, iterate, validate).
- A **message** is the uniform datum that flows through the expression, carrying
  content + a provenance trail + a validity flag.

## 2. The notation

| Glyph | ASCII | Name | APL analogue | Meaning |
|-------|-------|------|--------------|---------|
| `▷`  | `>>`  | pipe       | compose `∘`   | send output of left agent as input to right |
| `∥`  | `\|\|`  | fan-out    | —             | broadcast one message to N agents in parallel |
| `/`  | `/`   | reduce     | reduce `/`    | gather N messages into one via an aggregator |
| `¨`  | `..`  | each / map | each `¨`      | apply an agent to every element of a list message |
| `⍣`  | `**`  | iterate    | power `⍣`     | loop an agent until a predicate (or N times) |
| `?`  | `?`   | guard      | —             | validate a message against a predicate; route on fail |
| `→`  | `->`  | route      | —             | conditional hand-off to a named agent |
| `( )`| `( )` | group      | —             | grouping / precedence |

Precedence (loosest → tightest): `▷`  <  `/`  <  `∥`  <  `?` `⍣` `¨` (postfix) < atoms.

### Example expression

```
research ▷ (summarize ∥ critique) / merge ▷ factcheck? ▷ publish
```

Reads as: *run `research`; fan its result out to `summarize` and `critique` in
parallel; reduce both into one message with `merge`; pass through the `factcheck`
**guard** (which validates the claims); then `publish`.*

ASCII-equivalent (for keyboards without an APL layout):

```
research >> (summarize || critique) / merge >> factcheck? >> publish
```

## 3. The message model

Everything that flows on a wire is a `Message`:

```python
Message(
    content,          # the payload (str | dict | list)
    trail=[...],      # provenance: every agent that touched it
    valid=True,       # set False by a failed guard
    meta={...},       # arbitrary metadata (scores, costs, retries)
)
```

This is the "uniform array" of AAPL. Reduce/each operate over *lists* of
messages; guards flip `valid` and attach a `reason`.

## 4. Logic validation between agents

A **guard** (`agent?`) is the heart of "passing logic" between coworkers. A guard
wraps an agent's output in a *predicate*:

- A predicate is a pure function `Message -> (bool, reason)` OR an LLM-backed
  critic agent that returns a structured verdict.
- On pass, the message flows on unchanged.
- On fail, the message is marked `valid=False` and either (a) routed via `→` to a
  remediation agent, or (b) fed back into an `⍣` iterate loop for another attempt.

This lets workflows encode *contracts* between agents ("the summary must cite at
least 2 sources", "the JSON must parse", "the answer must not contradict the
question") without hard-coding control flow.

## 5. Architecture

```
            ┌────────────────────────────────────────────┐
 .aapl text │  research >> (a || b) / merge >> check?     │
            └───────────────┬────────────────────────────┘
                            │  parser.py  (tokenize → AST)
                            ▼
                      AAPL AST (ast.py)
                   /                    \
       runtime.py  (pure Python)     adk_bridge.py
       offline interpreter for       compiles AST →
       semantics + validation;       google.adk Sequential/
       no API key needed;            Parallel/Loop agents and
       used by the test suite        runs them via InMemoryRunner
```

Two back-ends, one AST:

- **`runtime.py`** — deterministic, dependency-light interpreter where agents are
  plain Python callables. Used to *test message-passing & validation logic*
  offline and in CI (no model calls).
- **`adk_bridge.py`** — compiles the same AST into a real Google ADK agent tree
  (`SequentialAgent`, `ParallelAgent`, `LoopAgent`, `LlmAgent`) wired through ADK
  session state, and runs it with `InMemoryRunner`.

Glyph → ADK mapping:

| AAPL | Google ADK construct |
|------|----------------------|
| `a ▷ b`        | `SequentialAgent(sub_agents=[a, b])` |
| `a ∥ b`        | `ParallelAgent(sub_agents=[a, b])` |
| `(... ) / m`   | `ParallelAgent(...)` followed by reducer `LlmAgent` m |
| `a⍣`           | `LoopAgent(sub_agents=[a], max_iterations=N)` |
| `a?`           | `LlmAgent` critic + escalation, or callback guard |
| messages       | ADK session `state` keys + `output_key` |

## 6. Roadmap / milestones

- [x] **M0 — Notation spec** (this document).
- [x] **M1 — Parser**: tokenizer + recursive-descent parser, glyph *and* ASCII
      syntax, full precedence, `tests/test_parser.py`.
- [x] **M2 — Runtime**: offline interpreter for `▷ ∥ / ¨ ⍣ ? →`, the `Message`
      model, and guards; `tests/test_runtime.py`, `tests/test_validation.py`.
- [x] **M3 — ADK bridge**: compile AST → ADK agent tree; `examples/adk_demo.py`.
- [x] **M4 — Examples**: research pipeline, map/reduce, validated retry loop.
- [ ] **M5 — Streaming & cost accounting** across agents (future).
- [ ] **M6 — Distributed transport** (agents on separate processes/hosts via a
      message bus) (future).

## 7. Running

```bash
pip install -r requirements.txt          # google-adk + pytest
python -m pytest -q                       # offline semantics + parser tests
python examples/offline_demo.py           # pure-Python, no API key
GOOGLE_API_KEY=... python examples/adk_demo.py   # real Gemini agents via ADK
```
