"""Offline interpreter for AAPL.

Executes an AAPL AST using pure-Python agent callables from a ``Registry``. No
API key or network is required, so this is what the test-suite and `offline_demo`
use to exercise message-passing and validation semantics deterministically.

Concurrency for ``∥`` (fan-out) uses a thread pool — agents are treated as
independent coworkers, so genuinely-parallel branches are evaluated together.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import List

from . import ast_nodes as A
from .message import Message
from .registry import Registry


class Interpreter:
    def __init__(self, registry: Registry, max_workers: int = 8):
        self.reg = registry
        self.max_workers = max_workers

    def run(self, node: A.Node, msg: Message) -> Message:
        """Evaluate ``node`` against an incoming ``msg`` and return the result."""
        return self._eval(node, msg)

    # ------------------------------------------------------------------ #
    def _eval(self, node: A.Node, msg: Message) -> Message:
        if isinstance(node, A.AgentRef):
            return self._call_agent(node.name, msg)
        if isinstance(node, A.Pipe):
            left = self._eval(node.left, msg)
            # A failed guard short-circuits the rest of the pipe unless it had a
            # remediation route (handled inside Guard).
            if not left.valid:
                return left
            return self._eval(node.right, left)
        if isinstance(node, A.Fanout):
            return self._eval_fanout(node, msg)
        if isinstance(node, A.Reduce):
            return self._eval_reduce(node, msg)
        if isinstance(node, A.Each):
            return self._eval_each(node, msg)
        if isinstance(node, A.Iterate):
            return self._eval_iterate(node, msg)
        if isinstance(node, A.Guard):
            return self._eval_guard(node, msg)
        if isinstance(node, A.Route):
            return self._eval_route(node, msg)
        raise TypeError(f"Unknown AST node: {node!r}")

    # ------------------------------------------------------------------ #
    def _call_agent(self, name: str, msg: Message) -> Message:
        fn = self.reg.get_agent(name)
        out = fn(msg)
        if isinstance(out, Message):
            # ensure provenance records this agent
            return out if out.trail and out.trail[-1] == name else out.touched_by(name)
        return msg.with_content(out, agent=name)

    def _eval_fanout(self, node: A.Fanout, msg: Message) -> Message:
        """Broadcast ``msg`` to every branch; return a Message whose content is
        the list of branch results (consumed by a following Reduce, or used as-is)."""
        with ThreadPoolExecutor(max_workers=self.max_workers) as ex:
            results: List[Message] = list(
                ex.map(lambda b: self._eval(b, msg.with_content(msg.content)), node.branches)
            )
        out = msg.with_content(results)
        out.meta = dict(out.meta, fanout=len(results))
        out.trail = msg.trail + [f"∥[{len(results)}]"]
        return out

    def _eval_reduce(self, node: A.Reduce, msg: Message) -> Message:
        produced = self._eval(node.source, msg)
        items = produced.content
        if not isinstance(items, list):
            items = [items if isinstance(items, Message) else produced]
        # The reducer agent receives a Message whose content is the list of
        # branch messages, and collapses it into one.
        bundle = produced.with_content(items)
        return self._eval(node.reducer, bundle)

    def _eval_each(self, node: A.Each, msg: Message) -> Message:
        items = msg.content
        if not isinstance(items, list):
            raise TypeError("`each` (¨) requires a list-valued message")
        elem_msgs = [msg.with_content(it) for it in items]
        with ThreadPoolExecutor(max_workers=self.max_workers) as ex:
            mapped = list(ex.map(lambda m: self._eval(node.agent, m), elem_msgs))
        out = msg.with_content([m.content for m in mapped])
        out.trail = msg.trail + ["¨"]
        return out

    def _eval_iterate(self, node: A.Iterate, msg: Message) -> Message:
        cur = msg
        pred = self.reg.get_predicate(node.until) if node.until else None
        for n in range(node.max_iters):
            cur = self._eval(node.agent, cur)
            cur.meta = dict(cur.meta, iterations=n + 1)
            if pred is not None:
                ok, reason = pred(cur)
                if ok:
                    cur.valid = True
                    return cur
                cur.valid = False
                cur.reason = reason
            elif cur.valid:
                return cur
        return cur

    def _eval_guard(self, node: A.Guard, msg: Message) -> Message:
        produced = self._eval(node.agent, msg)
        pred_name = node.predicate
        if pred_name is None and isinstance(node.agent, A.AgentRef):
            pred_name = self.reg.guard_defaults.get(node.agent.name)
        pred = self.reg.get_predicate(pred_name) if pred_name else None
        if pred is None:
            # No predicate bound -> guard is a no-op pass-through.
            return produced
        ok, reason = pred(produced)
        if ok:
            produced.valid = True
            return produced
        failed = produced.fail(reason)
        if node.on_fail is not None:
            return self._eval(node.on_fail, failed)
        return failed

    def _eval_route(self, node: A.Route, msg: Message) -> Message:
        produced = self._eval(node.source, msg)
        # Route hands off to target regardless; conditionality lives in guards.
        return self._eval(node.target, produced)


def run(node: A.Node, registry: Registry, content, **meta) -> Message:
    """Convenience: build an input Message and interpret ``node``."""
    msg = Message(content=content, meta=meta)
    return Interpreter(registry).run(node, msg)
