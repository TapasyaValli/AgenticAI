# PlacementPrep AI — Intelligent Placement Preparation Agent

An end-to-end **Agentic AI** workshop notebook (`agenticAI_Day1_6.ipynb`) that starts with a Day 1 warm-up example (*Sweet Crumbs Home Bakery* + Prompt Guard) and builds **PlacementPrep AI** from **Day 2 to Day 6** using Groq, LangChain, LangGraph, ChromaDB, Pydantic, and Google Sheets.

---

## Features

1. **Personalized Preparation Plan** — Builds daily study schedules tailored to the student's target role, available hours per day, and weak topics (`create_prep_plan`).
2. **Skill Gap Analysis** — Benchmarks scores across **Python, Java, DSA, SQL, and Aptitude** to identify priority gaps (`analyze_skill_gap`).
3. **AI Mock Interview** — Conducts Technical (DSA, Python/Java, SQL) and HR (STAR method) mock interviews (`interview_agent` + `search_prep_kb`).
4. **Answer Evaluation** — Evaluates student responses on a 10-point scale with strengths and actionable improvement suggestions.
5. **Resume Guidance** — Reviews resume bullets using ATS best practices and the XYZ impact formula (`resume_agent` + `search_prep_kb`).
6. **Progress Tracking** — Validates and logs practice/interview scores to **Google Sheets** (`PlacementPrep Progress`) with an automatic local fallback (`PROGRESS_FALLBACK`), and summarizes weak areas (`log_progress`, `get_progress_summary`).
7. **Daily Motivation** — Delivers personalized encouragement and a focused daily micro-task (`get_daily_motivation`).

---

## Notebook Progression

| Day | Focus | Key Concepts |
| :--- | :--- | :--- |
| **Day 1** | Warm-Up & Safety Guardrail | Bakery system prompt demo + `meta-llama/llama-prompt-guard-2-22m` prompt-injection scoring |
| **Day 2** | OpenAI-Compatible Client & Python Basics | Groq via `openai` SDK, dictionaries, JSON, `@log_call` decorator, sliding-window chat loop |
| **Day 3** | LangChain LCEL & Evaluation | `ChatPromptTemplate`, `MessagesPlaceholder` memory, `StrOutputParser`, automated test runner |
| **Day 4** | Tool Calling & Progress Sheet | Pydantic `ProgressEntry` validation, `@tool` functions, `create_agent`, Google Sheets (`gspread`) |
| **Day 5** | RAG & Per-User Memory | **ChromaDB** (`placement_prep_kb`) semantic retrieval + LangGraph `InMemorySaver` per-student threads |
| **Day 6** | Multi-Agent LangGraph Router | `with_structured_output(Intent)` + conditional `StateGraph` routing to `planner_agent`, `interview_agent`, `resume_agent`, and `coach_agent` |

---

## Tech Stack

- **LLM Inference & Safety:** Groq (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `meta-llama/llama-prompt-guard-2-22m`)
- **Frameworks:** LangChain, LangGraph, OpenAI Python SDK
- **Vector Store (RAG):** ChromaDB
- **Validation & Storage:** Pydantic, Google Sheets (`gspread`) with local in-memory fallback

---

## Quick Start

### Google Colab (Recommended)
1. Upload `agenticAI_Day1_6.ipynb` to [Google Colab](https://colab.research.google.com/).
2. Open **Secrets** (🔑 icon in the left sidebar), add `GROQ_API_KEY`, and enable **Notebook access**.
3. Run the cells in order from **Day 1** to **Day 6**:
   - In **Day 2**, type `quit` when prompted by `Student:` to exit the interactive loop cleanly.
   - In **Day 4**, allow Google authentication if prompted to create/open the `PlacementPrep Progress` Google Sheet.
   - Run **Day 4** and **Day 5** before **Day 6** so all tools and the ChromaDB collection are initialized.

### Local Jupyter
1. Set your Groq API key in your environment:
   ```bash
   export GROQ_API_KEY="your_groq_api_key"
   ```
   *(On Windows PowerShell: `$env:GROQ_API_KEY="your_groq_api_key"`)*
2. Open and run `agenticAI_Day1_6.ipynb`. When Google Colab auth is unavailable, Day 4 automatically falls back to storing progress logs in `PROGRESS_FALLBACK`.
