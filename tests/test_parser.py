from aapl import parse
from aapl.ast_nodes import AgentRef, Fanout, Guard, Iterate, Pipe, Reduce
from aapl.parser import ParseError
import pytest


def test_single_agent():
    assert parse("research") == AgentRef("research")


def test_pipe_glyph_and_ascii_equivalent():
    assert parse("a ▷ b") == parse("a >> b")
    assert parse("a ▷ b") == Pipe(AgentRef("a"), AgentRef("b"))


def test_pipe_is_left_associative():
    # a ▷ b ▷ c  ==  (a ▷ b) ▷ c
    assert parse("a ▷ b ▷ c") == Pipe(Pipe(AgentRef("a"), AgentRef("b")), AgentRef("c"))


def test_fanout_flattens():
    node = parse("a ∥ b ∥ c")
    assert isinstance(node, Fanout)
    assert [b.name for b in node.branches] == ["a", "b", "c"]


def test_fanout_binds_tighter_than_reduce():
    # a ∥ b / m  ==  (a ∥ b) / m
    node = parse("a ∥ b / m")
    assert isinstance(node, Reduce)
    assert isinstance(node.source, Fanout)
    assert node.reducer == AgentRef("m")


def test_reduce_looser_than_pipe_via_grouping():
    node = parse("research ▷ (a ∥ b) / merge")
    assert isinstance(node, Pipe)
    assert isinstance(node.right, Reduce)


def test_guard_postfix():
    node = parse("a ▷ b?")
    assert isinstance(node, Pipe)
    assert isinstance(node.right, Guard)
    assert node.right.agent == AgentRef("b")


def test_guard_with_failure_route():
    node = parse("check? → fix")
    assert isinstance(node, Guard)
    assert node.on_fail == AgentRef("fix")


def test_iterate_with_count():
    node = parse("draft⍣5")
    assert isinstance(node, Iterate)
    assert node.max_iters == 5


def test_iterate_ascii():
    assert parse("draft**5") == parse("draft⍣5")


def test_full_pipeline_glyph_equals_ascii():
    g = parse("research ▷ (summarize ∥ critique) / merge ▷ factcheck? ▷ publish")
    a = parse("research >> (summarize || critique) / merge >> factcheck? >> publish")
    assert g == a


def test_names_with_dashes_and_dots_in_identifiers():
    assert parse("data.loader") == AgentRef("data.loader")


def test_empty_raises():
    with pytest.raises(ParseError):
        parse("")


def test_unbalanced_paren_raises():
    with pytest.raises(ParseError):
        parse("(a ▷ b")
