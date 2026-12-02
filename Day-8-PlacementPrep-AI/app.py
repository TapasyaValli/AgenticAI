import logging
import sys
import uuid
from langgraph.types import Command
from langgraph.errors import GraphRecursionError

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[logging.FileHandler("team.log", encoding="utf-8"), logging.StreamHandler()],
)

from team import graph  # noqa: E402


print("=" * 68)
print("  PlacementPrep AI — Day 8 Multi-Agent Team with Supervisor")
print("=" * 68)
print("Type a student message, or start with 'Mentor:' for motivation posts.")
print("Type 'quit' to stop.\n")

while True:
    msg = input("\n> ").strip()
    if not msg:
        continue
    if msg.lower() == "quit":
        print("Session ended. Keep practicing!")
        break

    config = {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": 15}
    try:
        result = graph.invoke({"message": msg, "done": []}, config)
        if "__interrupt__" in result:
            s = result["__interrupt__"][0].value["session"]
            print(
                f"\nMENTOR, approve? {s['student']} · {s['target_role']} · "
                f"{s['focus_track']} · {s['hours_per_day']}h/day · {s['date']}"
            )
            result = graph.invoke(Command(resume=input("yes / no: ")), config)
        print("Bot:", result["reply"])
    except GraphRecursionError:
        print("Bot: Sorry, that took longer than expected. A placement mentor will reply personally.")
    except Exception:
        logging.getLogger("team").exception("error")
        print("Bot: Sorry, something went wrong. Please try again.")
