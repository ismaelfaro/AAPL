"""Tests for the 'pass logic / validate between agents' features: guards,
failure routing, and iterate-until-valid retry loops."""

from aapl import Interpreter, Message, Registry, parse, run


def test_guard_passes_valid_message():
    reg = Registry()

    @reg.agent("answer")
    def answer(msg):
        return "the sky is blue"

    @reg.predicate("nonempty")
    def nonempty(msg):
        return (bool(msg.content), "empty answer")

    reg.guard_defaults["answer"] = "nonempty"
    out = run(parse("answer?"), reg, "q")
    assert out.valid is True
    assert out.content == "the sky is blue"


def test_guard_marks_invalid_and_short_circuits_pipe():
    reg = Registry()

    @reg.agent("answer")
    def answer(msg):
        return ""

    @reg.agent("publish")
    def publish(msg):
        raise AssertionError("publish must not run on invalid message")

    @reg.predicate("nonempty")
    def nonempty(msg):
        return (bool(msg.content), "empty answer")

    reg.guard_defaults["answer"] = "nonempty"
    out = run(parse("answer? ▷ publish"), reg, "q")
    assert out.valid is False
    assert out.reason == "empty answer"
    assert "publish" not in out.trail


def test_guard_failure_routes_to_remediator():
    reg = Registry()

    @reg.agent("answer")
    def answer(msg):
        return ""

    @reg.agent("fix")
    def fix(msg):
        return "repaired answer"

    @reg.predicate("nonempty")
    def nonempty(msg):
        return (bool(msg.content), "empty answer")

    reg.guard_defaults["answer"] = "nonempty"
    out = run(parse("answer? → fix"), reg, "q")
    assert out.content == "repaired answer"
    assert "fix" in out.trail


def test_iterate_until_predicate_holds():
    reg = Registry()

    @reg.agent("increment")
    def increment(msg):
        return (msg.content or 0) + 1

    @reg.predicate("at_least_3")
    def at_least_3(msg):
        return (msg.content >= 3, f"only {msg.content}")

    # Manually attach the predicate to the Iterate node.
    ast = parse("increment⍣5")
    ast.until = "at_least_3"
    out = Interpreter(reg).run(ast, Message(content=0))
    assert out.content == 3
    assert out.meta["iterations"] == 3
    assert out.valid is True


def test_iterate_stops_at_max_when_predicate_never_holds():
    reg = Registry()

    @reg.agent("noop")
    def noop(msg):
        return msg.content

    @reg.predicate("never")
    def never(msg):
        return (False, "never satisfied")

    ast = parse("noop⍣4")
    ast.until = "never"
    out = Interpreter(reg).run(ast, Message(content=0))
    assert out.meta["iterations"] == 4
    assert out.valid is False


def test_validated_retry_loop_end_to_end():
    """A realistic 'coworker' loop: a drafter keeps improving until a critic's
    logic contract is satisfied, then the result is published."""
    reg = Registry()
    attempts = {"n": 0}

    @reg.agent("draft")
    def draft(msg):
        attempts["n"] += 1
        # quality improves with each attempt
        return {"text": "essay", "score": attempts["n"] * 0.4}

    @reg.predicate("good_enough")
    def good_enough(msg):
        score = msg.content["score"]
        return (score >= 0.8, f"score {score:.1f} < 0.8")

    @reg.agent("publish")
    def publish(msg):
        return f"PUBLISHED(score={msg.content['score']:.1f})"

    ast_loop = parse("draft⍣5")
    ast_loop.until = "good_enough"
    # draft⍣ until good_enough, then publish
    from aapl.ast_nodes import Pipe, AgentRef
    pipeline = Pipe(ast_loop, AgentRef("publish"))
    out = Interpreter(reg).run(pipeline, Message(content=None))
    assert out.content == "PUBLISHED(score=0.8)"
    assert attempts["n"] == 2
