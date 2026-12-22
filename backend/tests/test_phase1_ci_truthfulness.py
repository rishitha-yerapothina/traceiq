import unittest
from unittest.mock import patch

from services.github import GitHubAPIError, _parse_owner_repo, get_workflow_runs
from services.analyzer import _duration_seconds, _run_status
from ml import inference


class GitHubClientTests(unittest.TestCase):
    def test_parse_standard_repository_url(self):
        self.assertEqual(
            _parse_owner_repo("https://github.com/openai/traceiq.git"),
            ("openai", "traceiq"),
        )

    def test_reject_non_github_url(self):
        with self.assertRaises(ValueError):
            _parse_owner_repo("https://example.com/owner/repo")

    def test_missing_actions_runs_are_empty_not_success(self):
        with patch("services.github._request", side_effect=GitHubAPIError("not found", 404)):
            self.assertEqual(get_workflow_runs("https://github.com/openai/traceiq", "abc123"), [])

    def test_rate_limit_is_not_silently_converted_to_empty_runs(self):
        with patch("services.github._request", side_effect=GitHubAPIError("rate limited", 403)):
            with self.assertRaises(GitHubAPIError):
                get_workflow_runs("https://github.com/openai/traceiq", "abc123")


class WorkflowNormalizationTests(unittest.TestCase):
    def test_completed_run_uses_actual_conclusion(self):
        self.assertEqual(_run_status({"status": "completed", "conclusion": "failure"}), "failure")

    def test_active_run_stays_in_progress(self):
        self.assertEqual(_run_status({"status": "in_progress", "conclusion": None}), "in_progress")

    def test_missing_run_is_unknown(self):
        self.assertEqual(_run_status({}), "unknown")

    def test_duration_requires_both_timestamps(self):
        self.assertIsNone(_duration_seconds("2026-01-01T00:00:00Z", None))

    def test_duration_is_calculated_from_iso_timestamps(self):
        self.assertEqual(
            _duration_seconds("2026-01-01T00:00:00Z", "2026-01-01T00:01:30Z"),
            90.0,
        )


class PredictionTruthfulnessTests(unittest.TestCase):
    def test_missing_model_is_not_reported_as_a_pass(self):
        with patch.object(inference, "_load_pipeline", return_value=None):
            result = inference.predict_pipeline({})
        self.assertEqual(result["status"], "unavailable")
        self.assertIsNone(result["fail_probability"])


if __name__ == "__main__":
    unittest.main()
