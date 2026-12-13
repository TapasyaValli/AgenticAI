import csv
import logging
import os
import smtplib
from email.message import EmailMessage

import gspread
from dotenv import load_dotenv
from langchain.tools import tool
from langchain_groq import ChatGroq

load_dotenv()  # reads GROQ_API_KEY, Telegram, Sheets & Gmail settings from .env
log = logging.getLogger("team")

llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0.2, max_retries=3)

# Placement readiness benchmarks (out of 100)
BENCHMARKS = {
    "python": 75,
    "java": 70,
    "dsa": 80,
    "sql": 75,
    "aptitude": 70,
}

# Supported PlacementPrep AI session tracks and default durations (minutes)
PREP_TRACKS = {
    "personalized prep plan": 60,
    "skill gap analysis": 45,
    "mock interview": 45,
    "answer evaluation": 30,
    "resume guidance": 45,
    "progress tracking": 30,
    "daily motivation": 20,
}

PREP_KB = {
    "resume_bullets": "Resume Guidance: Use the XYZ formula (Accomplished X as measured by Y by doing Z). Start bullets with strong action verbs and quantify latency, accuracy, or user impact.",
    "resume_ats": "Resume ATS Rules: Keep resume to 1 page for freshers, avoid tables/graphics, match keywords from the job description, and list Skills, Projects, Education, and Internships clearly.",
    "resume_projects": "Resume Projects: Highlight 2-3 strong projects with tech stack, problem solved, architecture, and measurable outcome instead of generic 'built a website' descriptions.",
    "mock_dsa": "Technical Mock Interview (DSA): Ask candidates to clarify constraints, explain brute-force first, optimize time/space complexity, dry-run edge cases, and write clean code.",
    "mock_python_java": "Technical Mock Interview (Python/Java): Probe OOP principles, memory/mutability, collections, exception handling, concurrency basics, and real debugging scenarios.",
    "mock_sql": "Technical Mock Interview (SQL): Test JOIN types, GROUP BY vs HAVING, window functions (ROW_NUMBER, RANK), indexing, and query optimization.",
    "mock_hr": "HR Mock Interview: Ask behavioral questions using the STAR method (Situation, Task, Action, Result) covering teamwork, conflict, failure recovery, and 'Why this company?'.",
    "answer_eval_tech": "Answer Evaluation (Technical): Score 1-10 across correctness, time/space complexity awareness, edge cases, and clarity; always suggest one missing detail or cleaner example.",
    "answer_eval_hr": "Answer Evaluation (HR): Check for STAR structure, personal ownership ('I' vs 'we'), measurable outcome, and positive reflection; flag vague or overly long answers.",
    "aptitude_strategy": "Aptitude Strategy: Practice percentages, ratios, probability, and logical puzzles under a 60-second-per-question timer; review error logs weekly.",
    "dsa_roadmap": "DSA Roadmap: Master Arrays, Strings, Hashing, Two Pointers, Sliding Window, Recursion, Trees, and Graphs in order before attempting company-tagged DP problems.",
    "daily_mindset": "Daily Motivation & Burnout: Consistency beats cramming—focus on 1-2 deep study blocks daily, track small wins, and review solved mistakes every Sunday.",
}


def compute_schedule_breakdown(hours_per_day: int, weak_areas: str) -> str:
    """Split daily study hours into weak-area focus, mock/practice, and resume/notes review."""
    total_mins = max(1, hours_per_day) * 60
    weak_mins = int(total_mins * 0.50)
    practice_mins = int(total_mins * 0.30)
    review_mins = total_mins - weak_mins - practice_mins
    return (
        f"{weak_mins}m {weak_areas} focus | "
        f"{practice_mins}m timed practice/mock | "
        f"{review_mins}m resume & notes review"
    )


def save_prep_session_csv(session: dict, path: str = "data/prep_sessions.csv") -> None:
    """Fallback CSV storage from Day 8 so no approved prep session is ever lost."""
    os.makedirs("data", exist_ok=True)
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
    row = {k: session.get(k, "") for k in fieldnames}
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if is_new:
            writer.writeheader()
        writer.writerow(row)


# Google Sheets adapter (lazy/safe initialization + CSV fallback)
_sheet = None


def _get_sheet():
    global _sheet
    if _sheet is not None:
        return _sheet
    sheet_id = os.environ.get("SHEET_ID", "").strip()
    if not os.path.exists("credentials.json") or not sheet_id or sheet_id.startswith("your_"):
        return None
    gc = gspread.service_account(filename="credentials.json")
    _sheet = gc.open_by_key(sheet_id).sheet1
    return _sheet


def save_prep_session(session: dict) -> None:
    """Save an approved prep session to Google Sheets; fall back to CSV on failure."""
    row = [
        session.get("student", ""),
        session.get("target_role", "Software Engineer"),
        session.get("focus_track", ""),
        session.get("hours_per_day", 2),
        session.get("weak_areas", "DSA"),
        session.get("date", "Tomorrow"),
        session.get("include_mock_interview", False),
        session.get("schedule_split", ""),
    ]
    try:
        sheet = _get_sheet()
        if sheet is None:
            raise RuntimeError("Google Sheets credentials.json or SHEET_ID not configured")
        sheet.append_row(row)
        log.info("sheets: row added for %s", session.get("student"))
    except Exception:
        log.exception("Sheets failed; saved to CSV instead")
        save_prep_session_csv(session)


def send_email(to: str, subject: str, body: str) -> None:
    """Send a copy of the study card via Gmail SMTP App Password."""
    sender = os.environ.get("GMAIL_ADDRESS", "").strip()
    password = os.environ.get("GMAIL_APP_PASSWORD", "").strip()
    if not to or not sender or not password or password.startswith("your16"):
        log.warning("gmail: skipped sending email (missing GMAIL_ADDRESS, GMAIL_APP_PASSWORD, or recipient)")
        return
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = sender, to, subject
    msg.set_content(body)
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(sender, password)
            server.send_message(msg)
        log.info("gmail: sent '%s'", subject)
    except Exception:
        log.exception("Email failed")  # session is already saved; don't stop the team


# Persistent ChromaDB knowledge base (with lightweight keyword fallback if chromadb is absent)
try:
    import chromadb

    os.makedirs("data/chroma", exist_ok=True)
    chroma_client = chromadb.PersistentClient(path="data/chroma")
    prep_kb = chroma_client.get_or_create_collection(name="placement_prep_kb")
    prep_kb.upsert(ids=list(PREP_KB.keys()), documents=list(PREP_KB.values()))
except Exception:
    prep_kb = None


@tool
def analyze_skill_gap(
    python_score: int,
    java_score: int,
    dsa_score: int,
    sql_score: int,
    aptitude_score: int,
) -> str:
    """Compare a student's 0-100 scores against placement benchmarks and identify weak areas."""
    scores = {
        "python": python_score,
        "java": java_score,
        "dsa": dsa_score,
        "sql": sql_score,
        "aptitude": aptitude_score,
    }
    weak = [f"{k} ({v}/{BENCHMARKS[k]})" for k, v in scores.items() if v < BENCHMARKS[k]]
    strong = [f"{k} ({v}/{BENCHMARKS[k]})" for k, v in scores.items() if v >= BENCHMARKS[k]]
    if not weak:
        return f"All core areas meet benchmarks! Strong: {', '.join(strong)}."
    return f"Priority gaps: {', '.join(weak)}. On track: {', '.join(strong) if strong else 'None yet'}."


@tool
def create_prep_plan(target_role: str, hours_per_day: int, weak_topics: str) -> str:
    """Create a daily preparation schedule based on target job role, available hours, and weak topics."""
    if hours_per_day <= 0:
        return "Available hours per day must be greater than 0."
    split = compute_schedule_breakdown(hours_per_day, weak_topics)
    return f"Daily Plan for {target_role} ({hours_per_day} hrs/day): {split}."


@tool
def search_prep_kb(question: str) -> str:
    """Search PlacementPrep AI guidelines for resume tips, mock interview rubrics (DSA, Python/Java, SQL, HR),
    answer evaluation rules, aptitude strategy, and study roadmaps."""
    if prep_kb is not None:
        results = prep_kb.query(query_texts=[question], n_results=3)
        return "\n".join(results["documents"][0])
    q_words = set(question.lower().split())
    scored = sorted(
        PREP_KB.values(),
        key=lambda doc: len(q_words & set(doc.lower().split())),
        reverse=True,
    )
    return "\n".join(scored[:3])


@tool
def get_progress_summary(student: str) -> str:
    """Read approved preparation sessions for a student from Google Sheets (or CSV fallback)."""
    rows = []
    try:
        sheet = _get_sheet()
        if sheet is not None:
            rows = sheet.get_all_records()
    except Exception:
        rows = []

    if not rows and os.path.exists("data/prep_sessions.csv"):
        with open("data/prep_sessions.csv", "r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))

    matches = [r for r in rows if str(r.get("student", "")).lower() == student.lower().strip()]
    if not matches:
        return f"No logged prep sessions found yet for {student}."
    recent = [
        f"- {r['date']}: {r['focus_track']} for {r['target_role']} ({r['hours_per_day']}h/day, weak: {r['weak_areas']})"
        for r in matches[-5:]
    ]
    return "Recent approved sessions:\n" + "\n".join(recent)


@tool
def get_daily_motivation(student: str, target_role: str, weak_area: str) -> str:
    """Provide personalized encouragement and one concrete daily micro-task."""
    return (
        f"Keep going, {student}! Every focused session gets you closer to {target_role}. "
        f"Today's micro-task: spend 25 minutes solving 2 problems in {weak_area} and explain your logic aloud."
    )
