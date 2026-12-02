import uuid
from langgraph.types import Command
from graph import graph


def run_app():
    print("=" * 68)
    print("  PlacementPrep AI - Interactive Student & Mentor Approval CLI")
    print("=" * 68)
    print(
        "Example: 'I am Aarav, targeting Backend Engineer, 3 hours daily, "
        "weak in DSA and SQL, personalized prep plan for tomorrow'"
    )
    print("Type 'quit' or 'exit' to stop.\n")

    while True:
        try:
            msg = input("\nStudent (or 'quit'): ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting session.")
            break

        if not msg:
            continue
        if msg.lower() in ("quit", "exit"):
            print("Session ended. Keep practicing!")
            break

        thread_id = str(uuid.uuid4())
        config = {"configurable": {"thread_id": thread_id}}

        try:
            result = graph.invoke({"message": msg}, config)

            # Pause for Human-in-the-Loop Mentor Approval
            if "__interrupt__" in result:
                interrupt_val = result["__interrupt__"][0].value
                s = interrupt_val.get("session", {})

                print("\n" + "-" * 56)
                print(" [MENTOR APPROVAL REQUEST]")
                print(f" Student       : {s.get('student')}")
                print(f" Target Role   : {s.get('target_role')}")
                print(f" Focus Track   : {s.get('focus_track')}")
                print(f" Hours / Day   : {s.get('hours_per_day')}")
                print(f" Weak Areas    : {s.get('weak_areas')}")
                print(f" Date          : {s.get('date')}")
                print(f" Mock Interview: {s.get('include_mock_interview')}")
                print(f" Daily Split   : {s.get('schedule_split')}")
                print("-" * 56)

                answer = input("MENTOR: Approve this prep session? (yes / no): ").strip()
                result = graph.invoke(Command(resume=answer), config)

            print("\nPlacementPrep AI:", result.get("reply", "No reply generated."))

        except Exception as e:
            print(
                "\nPlacementPrep AI: Sorry, I couldn't process that request. "
                "Please mention your name, target role, study hours, and prep track."
            )
            print(f"                  (Validation note: {e})")


if __name__ == "__main__":
    run_app()
