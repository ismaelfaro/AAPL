"""AAPL → Google ADK demo: real multi-agent execution with Gemini.

Compiles an AAPL expression into a tree of google.adk agents and runs it with
the InMemoryRunner. This demonstrates interconnecting several agents, passing
messages between them via ADK session state, and inserting a validation guard
(a critic agent) on the wire.

Requires a configured model. For Gemini via Google AI Studio:

    export GOOGLE_API_KEY=...          # https://aistudio.google.com/apikey
    python examples/adk_demo.py

Run with --dry-run to compile and print the agent tree WITHOUT any model call,
so you can inspect the topology offline.
"""

import argparse
import asyncio
import os

from aapl import parse
from aapl.adk_bridge import AdkRegistry, compile_to_adk


def build_registry() -> AdkRegistry:
    reg = AdkRegistry(default_model="gemini-2.0-flash")

    reg.define(
        "researcher",
        instruction=(
            "You are a researcher. Given the user's topic, list 3 concise, "
            "factual bullet points about it."
        ),
        description="Gathers facts about a topic",
        output_key="research",
    )
    reg.define(
        "summarizer",
        instruction=(
            "Read {research} from session state and write a one-paragraph "
            "summary."
        ),
        description="Summarizes research",
        output_key="summary",
    )
    reg.define(
        "critic",
        instruction=(
            "Read {research} and point out the single weakest or least-"
            "supported claim. Be terse."
        ),
        description="Critiques research",
        output_key="critique",
    )
    reg.define(
        "merger",
        instruction=(
            "Combine {summary} and {critique} into a final briefing with a "
            "'Summary:' and a 'Caveat:' section."
        ),
        description="Merges summary and critique",
        output_key="briefing",
    )
    reg.define(
        "publisher",
        instruction="Format {briefing} as a short markdown report with a title.",
        description="Publishes the final report",
        output_key="report",
    )

    # A validation guard's critic: checks the briefing obeys a logic contract.
    reg.predicate(
        "has_caveat",
        "Inspect {briefing} in session state. Reply with JSON "
        '{"valid": <bool>, "reason": <string>}: valid is true only if the '
        "briefing contains a non-empty 'Caveat:' section.",
    )
    reg.guard_defaults["merger"] = "has_caveat"
    return reg


def print_tree(agent, indent=0):
    pad = "  " * indent
    kind = type(agent).__name__
    print(f"{pad}- {agent.name} [{kind}]")
    for sub in getattr(agent, "sub_agents", []) or []:
        print_tree(sub, indent + 1)


PROGRAM = "researcher ▷ (summarizer ∥ critic) / merger? ▷ publisher"


async def run_live(root, topic: str):
    from google.adk.runners import InMemoryRunner
    from google.genai import types

    runner = InMemoryRunner(agent=root, app_name="aapl_demo")
    session = await runner.session_service.create_session(
        app_name="aapl_demo", user_id="demo"
    )
    content = types.Content(role="user", parts=[types.Part(text=topic)])
    async for event in runner.run_async(
        user_id="demo", session_id=session.id, new_message=content
    ):
        if event.content and event.content.parts:
            text = "".join(p.text or "" for p in event.content.parts)
            if text.strip():
                print(f"[{event.author}] {text.strip()}\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default="tidal energy")
    ap.add_argument("--dry-run", action="store_true",
                    help="compile and print the agent tree without calling a model")
    args = ap.parse_args()

    print("AAPL program:", PROGRAM, "\n")
    ast = parse(PROGRAM)
    root = compile_to_adk(ast, build_registry())

    print("Compiled Google ADK agent tree:")
    print_tree(root)

    if args.dry_run:
        print("\n(dry run — no model called)")
        return

    if not (os.getenv("GOOGLE_API_KEY") or os.getenv("GOOGLE_GENAI_USE_VERTEXAI")):
        print("\nSet GOOGLE_API_KEY to run live, or pass --dry-run.")
        return

    asyncio.run(run_live(root, args.topic))


if __name__ == "__main__":
    main()
