# Agentic AI — PlacementPrep AI

An end-to-end **Agentic AI** learning and engineering repository progressing from Google Colab fundamentals (Days 1–6) to modular local VS Code multi-agent systems and real-world integrations (Days 7–9) for **PlacementPrep AI — Intelligent Placement Preparation Agent**.

---

## Repository Structure

| Module | Path | Focus |
| :--- | :--- | :--- |
| **Day 1** | [agenticAI_Day1.ipynb](./agenticAI_Day1.ipynb) | Introductory warm-up notebook & prompt guardrails |
| **Days 1–6** | [agenticAI_Day1_6(task) (1).ipynb](./agenticAI_Day1_6%28task%29%20%281%29.ipynb) | Colab progression: LLM basics, LCEL memory, tool calling, ChromaDB RAG, and LangGraph intent routing for all 7 PlacementPrep AI features |
| **Day 7** | [Day-7-PlacementPrep-AI/](./Day-7-PlacementPrep-AI/) | Modular VS Code project with Pydantic hand-off schema, CSV persistence, and **Human-in-the-Loop Mentor Approval** (`interrupt()`) |
| **Day 8** | [Day-8-PlacementPrep-AI/](./Day-8-PlacementPrep-AI/) | Multi-agent **Supervisor** workforce (`advisor`, `motivation`, `operations`, `mentor_approval`), persistent ChromaDB, `recursion_limit`, and `team.log` |
| **Day 9** | [Day-9-PlacementPrep-AI/](./Day-9-PlacementPrep-AI/) | Capstone adapters: **Telegram** bot (`bot.py`), **Google Sheets** logging with CSV fallback (`tools.py`), and **Gmail** Study Card delivery |

---

## Core PlacementPrep AI Features

1. **Personalized Preparation Plan** — Daily study schedules tailored to target role, available hours, and weak areas.
2. **Skill Gap Analysis** — Benchmarks across Python, Java, DSA, SQL, and Aptitude.
3. **AI Mock Interview** — Technical (DSA, Python/Java, SQL) and HR (STAR method) mock interviews.
4. **Answer Evaluation** — Rubric-based scoring and actionable improvement feedback.
5. **Resume Guidance** — ATS formatting rules and XYZ impact bullet rewrites.
6. **Progress Tracking** — Validated session persistence (`data/prep_sessions.csv` / Google Sheets).
7. **Daily Motivation** — Personalized encouragement, micro-tasks, and mentor-reviewed motivation drafts.

---

## Setup (Days 7–9)

Each local project folder (`Day-7-PlacementPrep-AI/`, `Day-8-PlacementPrep-AI/`, and `Day-9-PlacementPrep-AI/`) includes its own `requirements.txt`, `.env.example`, and `README.md` with step-by-step instructions:

```powershell
cd Day-8-PlacementPrep-AI   # or Day-7-PlacementPrep-AI / Day-9-PlacementPrep-AI
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # add your GROQ_API_KEY (and Telegram/Sheets/Gmail keys for Day 9)
python app.py               # use `python bot.py` for Day 9
```
