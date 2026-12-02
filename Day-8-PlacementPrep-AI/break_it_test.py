"""
Break-It-On-Purpose Experiment (Day 8 Lab — PlacementPrep AI)

Objective:
Remove the code rules from the supervisor and set `recursion_limit` to 6.
Run a student prep-session request and observe how `GraphRecursionError` stops
a looping supervisor, and inspect `team.log` to see the repeated steps.
"""

import json
import logging
import sys
import uuid
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphRecursionError
from langgraph.types import Command

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[logging.FileHandler("team.log", encoding="utf-8"), logging.StreamHandler()],
)
log = logging.getLogger("team")

from team import TeamState, SUPERVISOR_PROMPT, decider, route, after_approval  # noqa: E402
from agents import advisor, motivation, mentor_approval, operations, decline  # noqa: E402


def buggy_supervisor(state: TeamState) -> dict:
    """Supervisor WITHOUT the code rules (relies solely on the model)."""
    done = state.get("done", [])
    summary = {"message": state["message"], "done": done, "has_session": "session" in state}
    d = decider.invoke([("system", SUPERVISOR_PROMPT), ("human", json.dumps(summary))])
    log.info("buggy_supervisor -> %s (%s)", d.next, d.reason)
    return {"next": d.next}


def run_break_experiment():
    builder = StateGraph(TeamState)
    for name, fn in [
        ("supervisor", buggy_supervisor),
        ("advisor", advisor),
        ("motivation", motivation),
        ("mentor_approval", mentor_approval),
        ("operations", operations),
        ("decline", decline),
    ]:
        builder.add_node(name, fn)

    builder.add_edge(START, "supervisor")
    builder.add_conditional_edges(
        "supervisor",
        route,
        {
            "advisor": "advisor",
            "motivation": "motivation",
            "operations": "mentor_approval",
            "FINISH": END,
        },
    )
    builder.add_conditional_edges(
        "mentor_approval",
        after_approval,
        {"operations": "operations", "decline": "decline"},
    )
    for name in ["advisor", "motivation", "operations", "decline"]:
        builder.add_edge(name, "supervisor")

    buggy_graph = builder.compile(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": 6}
    msg = "I'm Aarav, targeting Backend Engineer, 3 hours daily, weak in DSA and SQL, book a personalized prep plan for tomorrow"

    print("\n--- Running Day 8 Break-It Experiment (no code rules, recursion_limit=6) ---")
    try:
        result = buggy_graph.invoke({"message": msg, "done": []}, config)
        if "__interrupt__" in result:
            result = buggy_graph.invoke(Command(resume="yes"), config)
        print("Finished with reply:", result.get("reply"))
    except GraphRecursionError:
        print("Caught GraphRecursionError! Stopped at recursion_limit=6.")
        print("Check team.log to see the steps taken before the fuse tripped.")


if __name__ == "__main__":
    run_break_experiment()
