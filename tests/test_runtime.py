from aapl import Interpreter, Message, Registry, parse, run


def make_registry():
    reg = Registry()

    @reg.agent("upper")
    def upper(msg):
        return str(msg.content).upper()

    @reg.agent("exclaim")
    def exclaim(msg):
        return f"{msg.content}!"

    @reg.agent("len")
    def length(msg):
        return len(msg.content)

    @reg.agent("double")
    def double(msg):
        return msg.content * 2

    return reg


def test_pipe_passes_message_through():
    reg = make_registry()
    out = run(parse("upper ▷ exclaim"), reg, "hi")
    assert out.content == "HI!"
    assert out.trail == ["upper", "exclaim"]


def test_provenance_trail_records_every_agent():
    reg = make_registry()
    out = run(parse("upper ▷ exclaim ▷ len"), reg, "hi")
    assert out.content == 3  # "HI!" -> length 3
    assert out.trail == ["upper", "exclaim", "len"]


def test_fanout_returns_list_of_branch_results():
    reg = make_registry()
    out = run(parse("upper ∥ exclaim"), reg, "hi")
    contents = sorted(m.content for m in out.content)
    assert contents == ["HI", "hi!"]
    assert out.meta["fanout"] == 2


def test_reduce_collapses_fanout():
    reg = make_registry()

    @reg.agent("join")
    def join(msg):
        # msg.content is the list of branch messages
        return " | ".join(str(m.content) for m in msg.content)

    out = run(parse("(upper ∥ exclaim) / join", ), reg, "hi")
    assert "HI" in out.content and "hi!" in out.content


def test_each_maps_over_list():
    reg = make_registry()
    out = run(parse("double¨"), reg, [1, 2, 3])
    assert out.content == [2, 4, 6]


def test_grouping_changes_evaluation():
    reg = make_registry()
    # research -> fanout(upper, exclaim) -> reduce(count branches)
    @reg.agent("count")
    def count(msg):
        return len(msg.content)

    out = run(parse("(upper ∥ exclaim ∥ len) / count"), reg, "hi")
    assert out.content == 3
