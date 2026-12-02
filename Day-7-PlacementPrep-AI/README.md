# Agentic AI — Day 7: PlacementPrep AI (VS Code, Hand-offs & Mentor Approval)

**Day 7** transitions **PlacementPrep AI** out of Google Colab notebooks into a modular local Python project built with **VS Code**, **LangGraph**, **Pydantic**, **python-dotenv**, and a virtual environment (`.venv`).

The project splits student intake from operational progress logging, separated by an explicit **Mentor Approval** gate (`interrupt()`).

---

## 1. Project Layout

```text
Day-7-PlacementPrep-AI/
├── .env.example        # Template for GROQ_API_KEY (copy to .env locally)
├── .gitignore          # Excludes .env, .venv/, __pycache__/, and data/*.csv
├── requirements.txt    # Dependencies (langchain, langchain-groq, langgraph, pydantic, python-dotenv)
├── data/
│   └── .gitkeep        # Keeps runtime CSV folder in Git without committing student logs
├── tools.py            # Prep tracks, benchmarks, schedule calculator, CSV persistence, offline fallback
├── graph.py            # PrepSessionRequest schema, PrepState, 4-node StateGraph, InMemorySaver
├── app.py              # Interactive CLI with mentor interrupt handling & Command(resume=...)
├── test_graph.py       # Automated tests for Pydantic validation, YES approval, and NO decline
├── break_it_test.py    # Break-It-On-Purpose experiment demonstrating interrupt node replay
└── README.md           # Documentation
```

---

## 2. Role Split: Placement Advisor vs Operations

1. **Role 1 — Placement Advisor (`advisor` node):**
   Talks with the student, identifies target job role, available daily hours, weak areas (`Python`, `Java`, `DSA`, `SQL`, `Aptitude`), and desired track, then builds a validated `PrepSessionRequest` draft with a 50/30/20 daily time breakdown.
2. **Mentor Approval Gate (`mentor_approval` node via `interrupt()`):**
   Pauses graph execution so a human mentor can review the drafted prep plan/mock interview before anything is saved.
3. **Role 2 — Placement Operations (`operations` node):**
   Runs **only** when `state["approved"] == True`, persists the approved session to `data/prep_sessions.csv`, and confirms the schedule back to the student.

---

## 3. Hand-off Schema & 4-Node Graph (`graph.py`)

The structured baton passed between `advisor` and `operations` is `PrepSessionRequest` (`focus_track` restricted to PlacementPrep AI's 7 core services: `personalized prep plan`, `skill gap analysis`, `mock interview`, `answer evaluation`, `resume guidance`, `progress tracking`, `daily motivation`, with `hours_per_day` constrained to `1..12`).

```mermaid
flowchart LR
    START([START]) --> advisor["advisor<br>(Intake & Schedule Split)"]
    advisor --> mentor["mentor_approval<br>(interrupt)"]
    mentor -- "state['approved'] == True" --> ops["operations<br>(save_prep_session)"]
    mentor -- "state['approved'] == False" --> dec["decline<br>(revise message)"]
    ops --> END_NODE([END])
    dec --> END_NODE
```

---

## 4. Setup & Running Locally

### 1. Create Virtual Environment & Install Dependencies
Windows (PowerShell):
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

macOS / Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure API Key
Copy `.env.example` to `.env` and add your Groq API key:
```env
GROQ_API_KEY=gsk_your_groq_api_key_here
```
*(If `.env` is left as the placeholder, `tools.py` automatically falls back to `FallbackStructuredExtractor` so tests and offline demos still run.)*

### 3. Run Automated Tests
```powershell
python test_graph.py
```
Verifies:
- Invalid `focus_track` rejected by Pydantic `ValidationError` before `mentor_approval`
- `YES` path pauses at `__interrupt__`, resumes with `Command(resume="yes")`, and adds **1 row** to `data/prep_sessions.csv`
- `NO` path pauses at `__interrupt__`, resumes with `Command(resume="no")`, and adds **0 rows**

### 4. Run Break-It-On-Purpose Experiment
```powershell
python break_it_test.py
```
Demonstrates why putting `save_prep_session()` **above** `interrupt()` causes **1 premature write** before approval and **2 duplicate rows** after `Command(resume="yes")` due to LangGraph replaying the interrupted node from line 1.

### 5. Launch Interactive CLI
```powershell
python app.py
```
Sample interaction:
```text
Student (or 'quit'): I am Aarav, targeting Backend Engineer, 3 hours daily, weak in DSA and SQL, personalized prep plan for tomorrow

--------------------------------------------------------
 [MENTOR APPROVAL REQUEST]
 Student       : Aarav
 Target Role   : Backend Engineer
 Focus Track   : personalized prep plan
 Hours / Day   : 3
 Weak Areas    : DSA, SQL
 Date          : tomorrow
 Mock Interview: False
 Daily Split   : 90m DSA, SQL focus | 54m timed practice/mock | 36m resume & notes review
--------------------------------------------------------
MENTOR: Approve this prep session? (yes / no): yes

PlacementPrep AI: Confirmed, Aarav! personalized prep plan for Backend Engineer scheduled for tomorrow (3 hrs/day: ...).
```
