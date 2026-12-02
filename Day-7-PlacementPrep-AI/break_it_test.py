"""
Break-It-On-Purpose Experiment (Day 7 Lab — PlacementPrep AI)

Objective:
Move `save_prep_session` ABOVE `interrupt()` in the approval node, approve once,
and count the rows in the CSV file. Explain why duplicate rows appear, and confirm
why saving must strictly occur in the downstream `operations` node AFTER approval.
"""

import os
import csv
import uuid
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt, Command
from tools import save_prep_session
from graph import PrepState, advisor, after_approval, decline

BREAK_CSV = "data/break_test_sessions.csv"


def count_rows(path: str = BREAK_CSV) -> int:
    if not os.path.exists(path):
        return 0
    with open(path, "r", encoding="utf-8") as f:
        rows = list(csv.reader(f))
        return max(0, len(rows) - 1) if rows else 0


def buggy_mentor_approval(state: PrepState) -> dict:
    """
    INTENTIONALLY BUGGY NODE:
    save_prep_session() is executed BEFORE interrupt()!
    """
    s = state.get("session", {})

    # BUG: Side effect executed before mentor approval!
    print("   [!] Executing save_prep_session() inside buggy_mentor_approval...")
    save_prep_session(s, path=BREAK_CSV)

    decision = interrupt({
        "question": "Approve this placement prep session?",
        "session": s,
    })
    return {"approved": str(decision).strip().lower() in ("yes", "y")}


def buggy_operations(state: PrepState) -> dict:
    s = state.get("session", {})
    return {
        "reply": f"Confirmed, {s['student']}! {s['focus_track']} scheduled for {s['date']}."
    }


def run_break_experiment():
    print("=" * 72)
    print(" EXPERIMENT: Break It On Purpose (save_prep_session above interrupt)")
    print("=" * 72)

    if os.path.exists(BREAK_CSV):
        os.remove(BREAK_CSV)

    builder = StateGraph(PrepState)
    builder.add_node("advisor", advisor)
    builder.add_node("buggy_mentor_approval", buggy_mentor_approval)
    builder.add_node("buggy_operations", buggy_operations)
    builder.add_node("decline", decline)

    builder.add_edge(START, "advisor")
    builder.add_edge("advisor", "buggy_mentor_approval")
    builder.add_conditional_edges(
        "buggy_mentor_approval",
        after_approval,
        {"operations": "buggy_operations", "decline": "decline"},
    )
    builder.add_edge("buggy_operations", END)
    builder.add_edge("decline", END)

    buggy_graph = builder.compile(checkpointer=InMemorySaver())

    thread_id = f"break-test-{uuid.uuid4()}"
    config = {"configurable": {"thread_id": thread_id}}
    msg = "I am Aarav, targeting Software Engineer, 3 hours daily, weak in DSA, personalized prep plan for tomorrow"

    print("\n--- Step 1: Invoking graph until interrupt() ---")
    res1 = buggy_graph.invoke({"message": msg}, config)
    rows_at_pause = count_rows()
    print(f"-> Graph reached interrupt: {'__interrupt__' in res1}")
    print(f"-> Row count in CSV BEFORE mentor even approved: {rows_at_pause} row(s)")
    assert rows_at_pause == 1, "save_prep_session executed prematurely before mentor answered!"

    print("\n--- Step 2: Resuming graph with Command(resume='yes') ---")
    res2 = buggy_graph.invoke(Command(resume="yes"), config)
    rows_after_resume = count_rows()
    print(f"-> Graph completed with reply: {res2['reply']}")
    print(f"-> Row count in CSV AFTER approving once: {rows_after_resume} row(s)")
    assert rows_after_resume == 2, "Row was duplicated due to node replay on resume!"

    print("\n" + "=" * 72)
    print(" EXPLANATION OF WHAT HAPPENED:")
    print("=" * 72)
    print("1. PREMATURE WRITE:")
    print("   When graph.invoke() ran, buggy_mentor_approval called save_prep_session()")
    print("   BEFORE interrupt(). The session was written to disk before the mentor approved.")
    print("   If the mentor had answered 'no', an unapproved plan would still be saved.")
    print()
    print("2. DUPLICATE WRITE ON RESUME:")
    print("   When graph.invoke(Command(resume='yes')) runs, LangGraph restores the checkpoint")
    print("   and RE-EXECUTES the paused node from its very first line up to interrupt().")
    print("   Because save_prep_session() was above interrupt(), it ran a SECOND time,")
    print("   creating a duplicate row for one student request.")
    print()
    print("3. ARCHITECTURAL FIX:")
    print("   Keep interrupt nodes side-effect free. Perform CSV/database writes ONLY inside")
    print("   the downstream `operations` node reached when state['approved'] == True.")
    print("=" * 72 + "\n")


if __name__ == "__main__":
    run_break_experiment()
