import os
import sys
import tempfile
import unittest
from unittest.mock import patch

from pydantic import ValidationError

os.environ.setdefault("GROQ_API_KEY", "test-groq-key")

DAY8_DIR = os.path.dirname(os.path.abspath(__file__))
if DAY8_DIR not in sys.path:
    sys.path.insert(0, DAY8_DIR)

import agents  # noqa: E402
import team  # noqa: E402
import tools  # noqa: E402


class TestPlacementPrepTools(unittest.TestCase):
    """Unit tests for deterministic Day 8 PlacementPrep AI tools."""

    def test_compute_schedule_breakdown(self):
        result = tools.compute_schedule_breakdown(2, "DSA")
        self.assertIn("60m DSA focus", result)
        self.assertIn("36m timed practice/mock", result)
        self.assertIn("24m resume & notes review", result)

    def test_compute_schedule_breakdown_clamps_zero_hours(self):
        result = tools.compute_schedule_breakdown(0, "SQL")
        self.assertIn("30m SQL focus", result)

    def test_analyze_skill_gap_with_gaps_and_all_met(self):
        gap_msg = tools.analyze_skill_gap.invoke(
            {
                "python_score": 80,
                "java_score": 60,
                "dsa_score": 50,
                "sql_score": 80,
                "aptitude_score": 75,
            }
        )
        self.assertIn("Priority gaps:", gap_msg)
        self.assertIn("java (60/70)", gap_msg)
        self.assertIn("dsa (50/80)", gap_msg)

        met_msg = tools.analyze_skill_gap.invoke(
            {
                "python_score": 90,
                "java_score": 85,
                "dsa_score": 85,
                "sql_score": 80,
                "aptitude_score": 75,
            }
        )
        self.assertIn("All core areas meet benchmarks!", met_msg)

    def test_create_prep_plan_validation(self):
        invalid = tools.create_prep_plan.invoke(
            {"target_role": "Backend Engineer", "hours_per_day": 0, "weak_topics": "DSA"}
        )
        self.assertIn("must be greater than 0", invalid)

        valid = tools.create_prep_plan.invoke(
            {"target_role": "Backend Engineer", "hours_per_day": 3, "weak_topics": "DSA & SQL"}
        )
        self.assertIn("Daily Plan for Backend Engineer (3 hrs/day)", valid)
        self.assertIn("90m DSA & SQL focus", valid)

    def test_search_prep_kb_keyword_fallback(self):
        with patch.object(tools, "prep_kb", None):
            result = tools.search_prep_kb.invoke({"question": "resume XYZ ATS bullets"})
        self.assertIn("XYZ formula", result)

    def test_save_and_read_progress_summary(self):
        orig_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmpdir:
            os.chdir(tmpdir)
            try:
                empty_msg = tools.get_progress_summary.invoke({"student": "Aarav"})
                self.assertIn("No logged prep sessions found", empty_msg)

                session = {
                    "student": "Aarav",
                    "target_role": "Backend Engineer",
                    "focus_track": "personalized prep plan",
                    "hours_per_day": 3,
                    "weak_areas": "DSA",
                    "date": "Tomorrow",
                    "include_mock_interview": True,
                    "schedule_split": "90m DSA focus | 54m timed practice/mock | 36m resume & notes review",
                }
                tools.save_prep_session(session)

                summary = tools.get_progress_summary.invoke({"student": "aarav"})
                self.assertIn("Recent approved sessions:", summary)
                self.assertIn("Backend Engineer", summary)
                self.assertIn("personalized prep plan", summary)
            finally:
                os.chdir(orig_cwd)


class TestAgentsAndSupervisor(unittest.TestCase):
    """Unit tests for Pydantic schemas, node outputs, and supervisor code rules."""

    def test_prep_session_schema_validation(self):
        valid = agents.PrepSession(
            student="Priya",
            target_role="Data Analyst",
            focus_track="mock interview",
            hours_per_day=2,
            weak_areas="SQL",
            date="Friday",
            include_mock_interview=True,
        )
        self.assertEqual(valid.student, "Priya")

        with self.assertRaises(ValidationError):
            agents.PrepSession(
                student="Priya",
                focus_track="invalid track",
                hours_per_day=2,
            )

        with self.assertRaises(ValidationError):
            agents.PrepSession(
                student="Priya",
                focus_track="mock interview",
                hours_per_day=24,
            )

    def test_supervisor_deterministic_code_rules(self):
        self.assertEqual(team.supervisor({"approved": True, "done": ["advisor"]})["next"], "FINISH")
        self.assertEqual(team.supervisor({"done": ["motivation"]})["next"], "FINISH")
        self.assertEqual(team.supervisor({"done": ["advisor"]})["next"], "FINISH")

    def test_after_approval_routing(self):
        self.assertEqual(team.after_approval({"approved": True}), "operations")
        self.assertEqual(team.after_approval({"approved": False}), "decline")

    def test_operations_and_decline_nodes(self):
        session = {
            "student": "Aarav",
            "target_role": "SDE",
            "focus_track": "personalized prep plan",
            "hours_per_day": 2,
            "weak_areas": "DSA",
            "date": "Monday",
            "include_mock_interview": False,
            "schedule_split": "60m DSA focus | 36m timed practice/mock | 24m resume & notes review",
        }
        with patch.object(agents, "save_prep_session") as mock_save:
            out = agents.operations({"session": session, "done": ["advisor"]})
        mock_save.assert_called_once_with(session)
        self.assertIn("Confirmed, Aarav!", out["reply"])
        self.assertIn("STUDY CARD", out["study_card"])
        self.assertEqual(out["done"], ["advisor", "operations"])

        declined = agents.decline({})
        self.assertIn("can't confirm this prep session", declined["reply"])


if __name__ == "__main__":
    unittest.main()
