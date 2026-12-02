from typing import Literal
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt
from tools import llm, compute_schedule_breakdown, save_prep_session, FallbackStructuredExtractor


# -------------------------------------------------------------
# 1. Pydantic Hand-off Schema (Advisor -> Mentor -> Operations)
# -------------------------------------------------------------
class PrepSessionRequest(BaseModel):
    """A placement preparation session or plan drafted from a student's message."""

    student: str = Field(description="Student's first name")
    target_role: str = Field(default="Software Engineer", description="Target job role")
    focus_track: Literal[
        "personalized prep plan",
        "skill gap analysis",
        "mock interview",
        "answer evaluation",
        "resume guidance",
        "progress tracking",
        "daily motivation",
    ] = Field(description="Primary PlacementPrep AI track requested")
    hours_per_day: int = Field(default=2, description="Available daily study hours", ge=1, le=12)
    weak_areas: str = Field(default="DSA", description="Weak areas across Python, Java, DSA, SQL, Aptitude")
    date: str = Field(default="Tomorrow", description="Start date or session date as stated by the student")
    include_mock_interview: bool = Field(
        default=False,
        description="True if the student wants a Technical/HR mock interview included",
    )


# -------------------------------------------------------------
# 2. Graph State
# -------------------------------------------------------------
class PrepState(TypedDict, total=False):
    message: str       # Student's raw chat message
    session: dict      # Clean structured draft prepared by Advisor
    approved: bool     # Decision recorded by the Mentor Approval node
    reply: str         # Final message back to the student


# -------------------------------------------------------------
# 3. Structured Extractor Configuration
# -------------------------------------------------------------
if llm is not None:
    extractor = llm.with_structured_output(PrepSessionRequest)
else:
    extractor = FallbackStructuredExtractor(PrepSessionRequest)


# -------------------------------------------------------------
# 4. Graph Nodes
# -------------------------------------------------------------
def advisor(state: PrepState) -> dict:
    """Advisor Node: Parses student goals and prepares a structured prep session draft."""
    session_obj = extractor.invoke(state["message"])
    session_dict = session_obj.model_dump()
    session_dict["schedule_split"] = compute_schedule_breakdown(
        session_dict["hours_per_day"],
        session_dict["weak_areas"],
    )
    return {"session": session_dict}


def mentor_approval(state: PrepState) -> dict:
    """Mentor Approval Node: Pauses execution and requests human mentor authorization."""
    session_info = state.get("session", {})
    decision = interrupt({
        "question": "Approve this placement prep session?",
        "session": session_info,
    })
    is_approved = str(decision).strip().lower() in ("yes", "y", "approve", "approved", "true")
    return {"approved": is_approved}


def operations(state: PrepState) -> dict:
    """Operations Node: Persists approved prep session to CSV and confirms the plan."""
    s = state.get("session", {})
    save_prep_session(s)
    return {
        "reply": (
            f"Confirmed, {s['student']}! {s['focus_track']} for {s['target_role']} "
            f"scheduled for {s['date']} ({s['hours_per_day']} hrs/day: {s['schedule_split']}). "
            "Stay consistent—every session builds placement readiness!"
        )
    }


def decline(state: PrepState) -> dict:
    """Decline Node: Responds politely when the mentor rejects or asks to revise the plan."""
    s = state.get("session", {})
    student_name = s.get("student", "Student")
    return {
        "reply": (
            f"Sorry {student_name}, we cannot confirm this prep session right now. "
            "Please adjust your daily hours or focus track with your mentor."
        )
    }


# -------------------------------------------------------------
# 5. Conditional Routing Logic
# -------------------------------------------------------------
def after_approval(state: PrepState) -> str:
    """Route to operations on approval; route to decline on rejection."""
    return "operations" if state.get("approved", False) else "decline"


# -------------------------------------------------------------
# 6. Graph Assembly & Compilation
# -------------------------------------------------------------
builder = StateGraph(PrepState)

builder.add_node("advisor", advisor)
builder.add_node("mentor_approval", mentor_approval)
builder.add_node("operations", operations)
builder.add_node("decline", decline)

builder.add_edge(START, "advisor")
builder.add_edge("advisor", "mentor_approval")
builder.add_conditional_edges(
    "mentor_approval",
    after_approval,
    {"operations": "operations", "decline": "decline"},
)
builder.add_edge("operations", END)
builder.add_edge("decline", END)

# Compile with InMemorySaver to persist state across interrupts
graph = builder.compile(checkpointer=InMemorySaver())
