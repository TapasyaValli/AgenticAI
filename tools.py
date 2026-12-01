import csv
import os
import re
from dotenv import load_dotenv

# Load secret environment variables from .env
load_dotenv()

# PlacementPrep AI service tracks and default session durations (minutes)
PREP_TRACKS = {
    "personalized prep plan": 60,
    "skill gap analysis": 45,
    "mock interview": 45,
    "answer evaluation": 30,
    "resume guidance": 45,
    "progress tracking": 30,
    "daily motivation": 20,
}

# Benchmark readiness targets (out of 100) for core placement subjects
BENCHMARKS = {
    "python": 75,
    "java": 70,
    "dsa": 80,
    "sql": 75,
    "aptitude": 70,
}


def compute_schedule_breakdown(hours_per_day: int, weak_areas: str) -> str:
    """Split daily study hours into focused weak-area study, mock/practice, and review."""
    total_mins = max(1, hours_per_day) * 60
    weak_mins = int(total_mins * 0.50)
    practice_mins = int(total_mins * 0.30)
    review_mins = total_mins - weak_mins - practice_mins
    return (
        f"{weak_mins}m {weak_areas} focus | "
        f"{practice_mins}m timed practice/mock | "
        f"{review_mins}m resume & notes review"
    )


def save_prep_session(session: dict, path: str = "data/prep_sessions.csv") -> None:
    """Append one approved PlacementPrep AI session/plan to the records CSV file."""
    os.makedirs(os.path.dirname(path) if os.path.dirname(path) else ".", exist_ok=True)
    is_new = not os.path.exists(path) or os.path.getsize(path) == 0
    fieldnames = [
        "student",
        "target_role",
        "focus_track",
        "hours_per_day",
        "weak_areas",
        "date",
        "include_mock_interview",
        "schedule_split",
    ]

    record = {
        "student": session.get("student", ""),
        "target_role": session.get("target_role", "Software Engineer"),
        "focus_track": session.get("focus_track", ""),
        "hours_per_day": session.get("hours_per_day", 2),
        "weak_areas": session.get("weak_areas", "dsa"),
        "date": session.get("date", "Tomorrow"),
        "include_mock_interview": session.get("include_mock_interview", False),
        "schedule_split": session.get("schedule_split", ""),
    }

    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if is_new:
            writer.writeheader()
        writer.writerow(record)


class FallbackStructuredExtractor:
    """Fallback extractor when GROQ_API_KEY is a placeholder or running offline."""

    def __init__(self, schema):
        self.schema = schema

    def invoke(self, message: str):
        msg = message.lower()

        # Extract daily study hours
        hours_match = re.search(r"(\d+)\s*(?:hours?|hrs?)\b", msg)
        hours_per_day = int(hours_match.group(1)) if hours_match else 2

        # Detect focus track
        focus_track = None
        for track in PREP_TRACKS:
            if track in msg:
                focus_track = track
                break
        if not focus_track:
            if "plan" in msg or "schedule" in msg:
                focus_track = "personalized prep plan"
            elif "gap" in msg or "weak" in msg and "score" in msg:
                focus_track = "skill gap analysis"
            elif "mock" in msg or "interview" in msg:
                focus_track = "mock interview"
            elif "evaluate" in msg or "evaluation" in msg:
                focus_track = "answer evaluation"
            elif "resume" in msg or "cv" in msg:
                focus_track = "resume guidance"
            elif "progress" in msg or "track" in msg:
                focus_track = "progress tracking"
            elif "motivat" in msg or "encourage" in msg:
                focus_track = "daily motivation"
            else:
                # Let Pydantic validation reject unknown tracks
                focus_track = "unknown"

        # Detect student name
        student = "Student"
        name_match = re.search(r"(?:i am|i'm|name is|this is)\s+([a-zA-Z]+)", msg, re.IGNORECASE)
        if name_match:
            student = name_match.group(1).capitalize()
        else:
            first_word = message.strip().split()[0].rstrip(",.!") if message.strip() else ""
            if first_word.isalpha() and first_word.lower() not in (
                "hi", "hello", "hey", "need", "help", "create", "schedule", "i"
            ):
                student = first_word.capitalize()

        # Detect target role
        target_role = "Software Engineer"
        role_match = re.search(
            r"(?:targeting|target role|for role|as a|become a)\s+([a-zA-Z ]+?)(?:,|\.|with|\d|\bfor\b|$)",
            msg,
            re.IGNORECASE,
        )
        if role_match:
            extracted_role = role_match.group(1).strip().title()
            if extracted_role:
                target_role = extracted_role

        # Detect weak areas across core skills
        found_weak = [skill.upper() if skill in ("dsa", "sql") else skill.capitalize()
                      for skill in BENCHMARKS if skill in msg]
        weak_areas = ", ".join(found_weak) if found_weak else "DSA"

        # Detect date
        date_match = re.search(
            r"(?:for|on|by|from)\s+([0-9]{1,2}(?:st|nd|rd|th)?\s+[a-zA-Z]+|[a-zA-Z]+\s+[0-9]{1,2}|tomorrow|today|friday|monday|tuesday|wednesday|thursday|saturday|sunday)",
            msg,
            re.IGNORECASE,
        )
        date = date_match.group(1) if date_match else "Tomorrow"

        # Detect mock interview flag
        include_mock = "mock" in msg or "interview" in msg

        return self.schema(
            student=student,
            target_role=target_role,
            focus_track=focus_track,
            hours_per_day=hours_per_day,
            weak_areas=weak_areas,
            date=date,
            include_mock_interview=include_mock,
        )


# Initialize ChatGroq LLM when a real API key is configured
groq_api_key = os.getenv("GROQ_API_KEY", "")
is_real_key = bool(groq_api_key and not groq_api_key.startswith("gsk_your_groq"))

if is_real_key:
    try:
        from langchain_groq import ChatGroq
        llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0.2, max_retries=3)
    except Exception:
        llm = None
else:
    llm = None
