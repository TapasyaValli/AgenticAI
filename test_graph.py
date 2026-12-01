import os
import csv
import uuid
from langgraph.types import Command
from pydantic import ValidationError
from graph import graph, PrepSessionRequest

TEST_CSV = "data/prep_sessions.csv"


def count_csv_rows(path: str = TEST_CSV) -> int:
    """Return number of data rows in the target CSV file (excluding header)."""
    if not os.path.exists(path):
        return 0
    with open(path, "r", encoding="utf-8") as f:
        rows = list(csv.reader(f))
        return max(0, len(rows) - 1) if rows else 0


def test_yes_approval_path():
    """Test YES approval flow: StateGraph reaches operations and saves 1 CSV row."""
    initial_rows = count_csv_rows()
    thread_id = f"test-yes-{uuid.uuid4()}"
    config = {"configurable": {"thread_id": thread_id}}

    msg = (
        "I am Aarav, targeting Software Engineer, 3 hours daily, "
        "weak in DSA and SQL, personalized prep plan for tomorrow"
    )
    result = graph.invoke({"message": msg}, config)

    # 1. Assert graph paused at mentor interrupt
    assert "__interrupt__" in result, "Graph must pause at mentor_approval with __interrupt__"
    payload = result["__interrupt__"][0].value
    session = payload["session"]

    assert session["student"] == "Aarav"
    assert session["focus_track"] == "personalized prep plan"
    assert session["hours_per_day"] == 3

    # 2. Resume with "yes"
    resumed = graph.invoke(Command(resume="yes"), config)

    # 3. Assert reply and CSV row count incremented by 1
    assert "Confirmed, Aarav!" in resumed["reply"]
    assert "personalized prep plan" in resumed["reply"]

    final_rows = count_csv_rows()
    assert final_rows == initial_rows + 1, f"Expected 1 new row, got {final_rows - initial_rows}"
    print(" [PASS] test_yes_approval_path succeeded!")


def test_no_decline_path():
    """Test NO rejection flow: StateGraph reaches decline and writes 0 CSV rows."""
    initial_rows = count_csv_rows()
    thread_id = f"test-no-{uuid.uuid4()}"
    config = {"configurable": {"thread_id": thread_id}}

    msg = "I am Priya, targeting Data Analyst, 2 hours daily, weak in SQL, mock interview for Friday"
    result = graph.invoke({"message": msg}, config)

    assert "__interrupt__" in result, "Graph must pause at mentor_approval"
    session = result["__interrupt__"][0].value["session"]
    assert session["student"] == "Priya"
    assert session["focus_track"] == "mock interview"

    # Resume with "no"
    resumed = graph.invoke(Command(resume="no"), config)

    assert "cannot confirm this prep session" in resumed["reply"]
    final_rows = count_csv_rows()
    assert final_rows == initial_rows, (
        f"No rows should be added on decline, but rows changed from {initial_rows} to {final_rows}"
    )
    print(" [PASS] test_no_decline_path succeeded!")


def test_pydantic_invalid_track_rejected():
    """Test that invalid prep tracks fail Pydantic validation before mentor interrupt."""
    try:
        PrepSessionRequest(
            student="Alice",
            target_role="Backend Engineer",
            focus_track="gaming marathon",
            hours_per_day=2,
            weak_areas="DSA",
            date="tomorrow",
        )
        assert False, "Pydantic should have raised ValidationError for invalid focus_track"
    except ValidationError:
        print(" [PASS] test_pydantic_invalid_track_rejected succeeded!")


if __name__ == "__main__":
    print("\n--- Running Day 7 PlacementPrep AI Approval Graph Tests ---")
    test_pydantic_invalid_track_rejected()
    test_yes_approval_path()
    test_no_decline_path()
    print("\nAll automated tests passed successfully!\n")
