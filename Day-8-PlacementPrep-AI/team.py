import json
import logging
from typing import Literal
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from tools import llm
from agents import advisor, motivation, mentor_approval, operations, decline

log = logging.getLogger("team")


# Shared-State Contract:
#   message         written by: app              read by: supervisor, advisor, motivation
#   reply           written by: each agent       read by: app (shown to user)
#   session         written by: advisor ONLY     read by: mentor_approval, operations
#   approved        written by: mentor_approval  read by: supervisor, after_approval
#   study_card      written by: operations ONLY  read by: app
#   motivation_note written by: motivation ONLY  read by: mentor / app
#   done            each agent appends its name  read by: supervisor
#   next            written by: supervisor ONLY  read by: routing edge
class TeamState(TypedDict, total=False):
    message: str
    reply: str
    session: dict
    approved: bool
    study_card: str
    motivation_note: str
    done: list
    next: str


class Decision(BaseModel):
    next: Literal["motivation", "advisor", "operations", "FINISH"]
    reason: str = Field(description="One short reason")


SUPERVISOR_PROMPT = """You manage the PlacementPrep AI team. Choose who works next.
- motivation: the MENTOR asks for a motivation post, daily challenge, or announcement (messages starting "Mentor:").
- advisor: a STUDENT asks about prep plans, skill gaps, mock interviews, answer evaluation, resume tips, or progress.
- operations: a complete prep session exists (has_session is true) and hasn't been processed yet.
- FINISH: the request has been fully handled.
Each worker acts at most once per request."""

decider = llm.with_structured_output(Decision)


def supervisor(state: TeamState) -> dict:
    done = state.get("done", [])
    # 1. Hard rules in code: certain, free, instant
    if "approved" in state:
        nxt, why = "FINISH", "prep session handled"
    elif "motivation" in done:
        nxt, why = "FINISH", "motivation drafted"
    elif "advisor" in done and not state.get("session"):
        nxt, why = "FINISH", "student answered"
    # 2. Judgement from the model
    else:
        summary = {"message": state["message"], "done": done, "has_session": "session" in state}
        d = decider.invoke([("system", SUPERVISOR_PROMPT), ("human", json.dumps(summary))])
        nxt, why = d.next, d.reason
    log.info("supervisor -> %s (%s)", nxt, why)
    return {"next": nxt}


def route(state: TeamState) -> str:
    return state["next"]


def after_approval(state: TeamState) -> str:
    return "operations" if state["approved"] else "decline"


builder = StateGraph(TeamState)
for name, fn in [
    ("supervisor", supervisor),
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
        "operations": "mentor_approval",  # operations ALWAYS goes through mentor approval
        "FINISH": END,
    },
)
builder.add_conditional_edges(
    "mentor_approval",
    after_approval,
    {"operations": "operations", "decline": "decline"},
)
for name in ["advisor", "motivation", "operations", "decline"]:
    builder.add_edge(name, "supervisor")  # everyone reports back

graph = builder.compile(checkpointer=InMemorySaver())
