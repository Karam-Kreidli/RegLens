"""DET-4 must label a one-person result honestly and reject incomplete rows."""
import csv
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("det4_scorecard", ROOT / "tools/scorecard.py")
scorecard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scorecard)


class ScorecardTests(unittest.TestCase):
    def test_fixed_sample_and_pending_review(self):
        with scorecard.SHEET.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 20)
        self.assertEqual(sum(row["source_quotes_verified"] == "yes" for row in rows), 20)
        self.assertTrue(all(not row["reviewer_1_label"] and not row["reviewer_2_label"] for row in rows))
        result, pending = scorecard.score()
        self.assertEqual(result["reviewed"], 0)
        self.assertEqual(len(pending), 20)

    def test_two_distinct_reviews_and_consensus_required(self):
        with scorecard.SHEET.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        rows[0].update(reviewer_1="Person A", reviewer_1_label="action correct",
                       reviewer_1_reason="Source supports the shared definition.",
                       reviewer_2="Person B", reviewer_2_label="action wrong",
                       reviewer_2_reason="Local scope may differ.")
        with TemporaryDirectory() as folder:
            path = Path(folder) / "review.csv"
            with path.open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=scorecard.HEADERS)
                writer.writeheader()
                writer.writerows(rows)
            with patch.object(scorecard, "SHEET", path):
                with self.assertRaisesRegex(ValueError, "consensus"):
                    scorecard.score()
                rows[0].update(consensus_label="action wrong",
                               consensus_reason="Reviewers checked the specific publication precedence.")
                with path.open("w", encoding="utf-8-sig", newline="") as handle:
                    writer = csv.DictWriter(handle, fieldnames=scorecard.HEADERS)
                    writer.writeheader()
                    writer.writerows(rows)
                result, pending = scorecard.score()
                self.assertEqual(result["reviewed"], 1)
                self.assertEqual(result["action_wrong"], 1)
                self.assertEqual(len(pending), 19)

    def test_single_review_is_scored_as_single_review(self):
        with scorecard.SHEET.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        rows[0].update(reviewer_1="Person A", reviewer_1_label="action correct",
                       reviewer_1_reason="Definition repeats the CAR-DEF source.")
        with TemporaryDirectory() as folder:
            path = Path(folder) / "review.csv"
            with path.open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=scorecard.HEADERS)
                writer.writeheader()
                writer.writerows(rows)
            with patch.object(scorecard, "SHEET", path):
                result, pending = scorecard.score()
        self.assertEqual(result["review_method"], "single reviewer")
        self.assertEqual(result["action_correct"], 1)
        self.assertEqual(len(pending), 19)


if __name__ == "__main__":
    unittest.main()
