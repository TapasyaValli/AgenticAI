import logging
import os
from typing import Literal, Optional
from pydantic import BaseModel, Field
from langchain.agents import create_agent
from langgraph.types import interrupt
from tools import (
    llm,
    compute_schedule_breakdown,
    analyze_skill_gap,
    create_prep_plan,
    search_prep_kb,
    get_progress_summary,
    get_daily_motivation,
    save_prep_session,
    send_email,
)

log = logging.getLogger("team")


class PrepSession(BaseModel):
    """Structured placement preparation session drafted from a student's message."""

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
    ] = Field(description="Primary PlacementPrep AI service track")
    hours_per_day: int = Field(default=2, description="Available daily study hours", ge=1, le=12)
    weak_areas: str = Field(default="DSA", description="Weak areas across Python, Java, DSA, SQL, Aptitude")
    date: str = Field(default="Tomorrow", description="Start date or session date as stated by the student")
    include_mock_interview: bool = Field(
        default=False,
        description="True if student requested a Technical or HR mock interview",
    )


class SessionCheck(BaseModel):
    """Checks whether the student gave complete details to book/save a prep session."""

    complete: bool = Field(
        description=(
            "True ONLY if the student explicitly wants to book, save, or schedule a prep session/plan "
            "AND gave their name, focus track, daily hours, and start date"
        )
    )
    session: Optional[PrepSession] = Field(
        default=None,
        description="Fill only when complete is true",
    )


ADVISOR_PROMPT = """You are the Student Prep Advisor for PlacementPrep AI.
Use analyze_skill_gap, create_prep_plan, search_prep_kb, get_progress_summary, and get_daily_motivation; never guess.
Cover all student requests:
- Personalized prep plans & skill gap analysis (Python, Java, DSA, SQL, Aptitude)
- Technical (DSA, Python/Java, SQL) & HR mock interviews (ask one sharp question at a time)
- Answer evaluation (score /10 + strengths + 2 concrete improvements)
- Resume guidance (XYZ bullets & ATS rules)
- Progress checks & daily motivation
If the student wants to book/lock a complete prep session (name, track, hours/day, date), summarize the plan
and tell them the mentor will confirm it. Never invent company-specific cutoffs. Under 80 words."""

advisor_agent = create_agent(
    model=llm,
    tools=[
        analyze_skill_gap,
        create_prep_plan,
        search_prep_kb,
        get_progress_summary,
        get_daily_motivation,
    ],
    system_prompt=ADVISOR_PROMPT,
)
checker = llm.with_structured_output(SessionCheck)


def advisor(state: dict) -> dict:
    """Role 2: Student-facing advisor, mock interviewer, evaluator, and resume coach."""
    result = advisor_agent.invoke({"messages": [{"role": "user", "content": state["message"]}]})
    update = {
        "reply": result["messages"][-1].content,
        "done": state.get("done", []) + ["advisor"],
    }
    try:
        check = checker.invoke([
            (
                "system",
                "Extract whether the student explicitly wants to book/save a prep session and gave ALL "
                "required fields (student name, focus_track, hours_per_day, date). "
                "Do NOT answer the student's question—only call the SessionCheck tool.",
            ),
            ("human", state["message"]),
        ])
        if check.complete and check.session:
            s = check.session.model_dump()
            s["schedule_split"] = compute_schedule_breakdown(s["hours_per_day"], s["weak_areas"])
            update["session"] = s
    except Exception as exc:
        log.warning("advisor: SessionCheck skipped (%s)", exc)
    log.info("advisor: session=%s", update.get("session"))
    return update


def motivation(state: dict) -> dict:
    """Role 1: Drafts mentor-requested motivation posts, challenges, and study nudges (never publishes)."""
    note = llm.invoke([
        (
            "system",
            "You write short, energizing placement-prep motivation posts and daily study challenges "
            "for PlacementPrep AI. Under 45 words. Never invent company hiring stats or cutoffs.",
        ),
        ("human", state["message"]),
    ]).content
    log.info("motivation: draft motivation note written")
    return {
        "motivation_note": note,
        "reply": "Draft motivation post for mentor review:\n" + note,
        "done": state.get("done", []) + ["motivation"],
    }


def mentor_approval(state: dict) -> dict:
    """Human-in-the-loop gate before saving a student's prep session to Google Sheets / CSV."""
    decision = interrupt({"question": "Approve this placement prep session?", "session": state["session"]})
    approved = str(decision).strip().lower() in ("yes", "y", "approve", "approved", "true")
    log.info("mentor_approval: approved=%s", approved)
    return {"approved": approved}


def operations(state: dict) -> dict:
    """Role 3: Saves approved prep sessions to Google Sheets (or CSV fallback) and emails the study card."""
    s = state["session"]
    save_prep_session(s)
    study_card = (
        f"STUDY CARD · PlacementPrep AI\n"
        f"{s['student']} · Target: {s['target_role']} · Track: {s['focus_track']}\n"
        f"Schedule ({s['hours_per_day']}h/day from {s['date']}): {s['schedule_split']}\n"
        f"Mock Interview Included: {'Yes' if s['include_mock_interview'] else 'No'}"
    )
    recipient = os.environ.get("OWNER_EMAIL", "").strip()
    send_email(recipient, f"Study Card: {s['student']} · {s['target_role']}", study_card)
    log.info("operations: saved and issued study card for %s", s["student"])
    return {
        "study_card": study_card,
        "reply": f"Confirmed, {s['student']}!\n{study_card}",
        "done": state.get("done", []) + ["operations"],
    }


def decline(state: dict) -> dict:
    """Polite rejection response when the mentor declines the drafted prep session."""
    log.info("decline: mentor said no")
    return {
        "reply": "Sorry, we can't confirm this prep session right now. Your mentor will suggest a revised schedule shortly."
    }
