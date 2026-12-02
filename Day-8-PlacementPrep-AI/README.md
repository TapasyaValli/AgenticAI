# Agentic AI — Day 8: PlacementPrep AI Workforce with a Supervisor

**Day 8** scales **PlacementPrep AI** into a full multi-agent workforce in VS Code: **Motivation**, **Student Prep Advisor**, and **Operations**, coordinated by a **Supervisor** with code rules + structured LLM routing, human-in-the-loop **Mentor Approval**, a **recursion limit** safety fuse, and persistent **logging** (`team.log`).

---

## 1. Role Cards

| | Motivation | Student Prep Advisor | Operations |
| :--- | :--- | :--- | :--- |
| **Job** | Draft daily motivation posts and study challenges for mentors | Answer prep questions, run skill gap analysis, conduct Tech/HR mock interviews, evaluate answers, review resumes, and collect complete prep session requests | Save approved prep sessions and generate formatted study cards |
| **Tools** | None (writing only) | `analyze_skill_gap`, `create_prep_plan`, `search_prep_kb`, `get_progress_summary`, `get_daily_motivation` | `save_prep_session` |
| **Reads** | `message` | `message` | `session` |
| **Writes** | `motivation_note`, `reply`, `done` | `reply`, `session`, `done` | `study_card`, `reply`, `done` |
| **Needs approval?** | Yes (mentor reviews draft before sharing) | Only when booking a session into permanent progress records | Yes, always via `mentor_approval` (`interrupt()`) |
| **Never** | Invent hiring stats or company cutoffs | Save sessions directly to CSV or skip mentor approval | Conduct open-ended interviews or edit `session` |

---

## 2. Shared-State Contract (`TeamState` in `team.py`)

```python
class TeamState(TypedDict, total=False):
    message: str          # written by: app               read by: supervisor, advisor, motivation
    reply: str            # written by: each agent        read by: app (shown to user)
    session: dict         # written by: advisor ONLY      read by: mentor_approval, operations
    approved: bool        # written by: mentor_approval   read by: supervisor, after_approval
    study_card: str       # written by: operations ONLY   read by: app
    motivation_note: str  # written by: motivation ONLY   read by: mentor / app
    done: list            # each agent appends its name   read by: supervisor
    next: str             # written by: supervisor ONLY   read by: routing edge
```

---

## 3. Architecture & Project Structure

```text
Day-8-PlacementPrep-AI/
├── .env.example        # Template for GROQ_API_KEY
├── .gitignore          # Excludes .env, .venv/, team.log, data/*.csv, data/chroma/
├── requirements.txt    # langchain, langchain-groq, langgraph, pydantic, python-dotenv, chromadb
├── data/
│   └── .gitkeep
├── tools.py            # llm, BENCHMARKS, ChromaDB PersistentClient, 5 @tool functions, save_prep_session
├── agents.py           # advisor, motivation, mentor_approval, operations, decline
├── team.py             # TeamState, supervisor (code rules + structured Decision), graph
├── app.py              # CLI runner with logging + recursion_limit=15 + GraphRecursionError handling
├── break_it_test.py    # Break-It-On-Purpose lab (removes supervisor code rules, recursion_limit=6)
└── README.md           # Role cards, contract, architecture, and sign-off tests
```

```mermaid
flowchart LR
    START([START]) --> sup["supervisor<br>(rules first, then model)"]
    sup --> mot["motivation"]
    sup --> adv["advisor"]
    sup -- "operations" --> appr["mentor_approval<br>(interrupt)"]
    appr -- "approved == True" --> ops["operations<br>(save_prep_session + study_card)"]
    appr -- "approved == False" --> dec["decline"]
    mot --> sup
    adv --> sup
    ops --> sup
    dec --> sup
    sup -- "FINISH" --> END_NODE([END])
```

---

## 4. Setup & Running Locally

1. Create a virtual environment and install dependencies:
   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and set your `GROQ_API_KEY`.
3. Launch the team CLI:
   ```powershell
   python app.py
   ```

### Multi-Agent Sign-Off Tests
1. **FAQ / Resume / Skill Gap (No approval):**
   `"How should I improve my resume bullet: Built a website?"` → `advisor` answers using `search_prep_kb` → `FINISH`.
2. **Mock Interview / Answer Evaluation (No approval):**
   `"Evaluate my answer: A Python tuple is immutable while a list is mutable."` → `advisor` evaluates `/10` + improvements → `FINISH`.
3. **Complete Prep Session Booking (YES approval):**
   `"I'm Aarav, targeting Backend Engineer, 3 hours daily, weak in DSA and SQL, personalized prep plan for tomorrow"` → `advisor` → `mentor_approval` → **`yes`** → `operations` → prints `STUDY CARD` and appends a row to `data/prep_sessions.csv`.
4. **Complete Prep Session Booking (NO decline):**
   Same request, answer **`no`** → `decline` → `data/prep_sessions.csv` is unchanged.
5. **Mentor Motivation Draft:**
   `"Mentor: write a daily motivation post for students struggling with DSA"` → `motivation` drafts post → `FINISH`.
6. **Check `team.log`:** Confirm every supervisor routing decision + reason, agent output, and mentor approval is recorded.

### Break-It-On-Purpose Experiment
```powershell
python break_it_test.py
```
Runs the supervisor **without** code rules and with `recursion_limit=6`, demonstrating how `GraphRecursionError` stops runaway loops and how `team.log` reveals each repeated step.
