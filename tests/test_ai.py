"""Offline contract checks for the AI review layer."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import ai_assist


ROOT = Path(__file__).resolve().parents[1]


class DraftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.articles = json.loads((ROOT / "data/articles.json").read_text(encoding="utf-8"))
        cls.cases = json.loads((ROOT / "data/mock_cases.json").read_text(encoding="utf-8"))

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        cache = Path(self.tmp.name) / "ai_cases.json"
        self.path_patch = patch.object(ai_assist, "_cache_path", return_value=cache)
        self.path_patch.start()
        self.addCleanup(self.path_patch.stop)

    def _fake(self, case, quote=None):
        place = case["places"][0]
        return json.dumps({
            "action": case["action"], "justification": case["reason"],
            "proposed_text": "Expert-reviewed replacement goes here.",
            "placement": case["home"], "changes_per_place": [],
            "expert_checks": ["Confirm the intended scope."],
            "citations": [{"article_id": place["article_id"],
                           "quote": quote if quote is not None else place["quote"]}],
        })

    def test_all_mock_cases_fill_offline_prompt(self):
        with patch.object(ai_assist, "_setting", return_value=""):
            for case in self.cases:
                result = ai_assist.draft_case(case, self.articles)
                self.assertEqual(result["mode"], "manual")
                self.assertIn(case["title"], result["prompt"])
                for place in case["places"]:
                    self.assertIn(place["article_id"], result["prompt"])
                self.assertFalse(result["citations_verified"])

    def test_manual_setting_overrides_existing_key(self):
        case = self.cases[0]
        with patch.object(ai_assist, "_setting", side_effect=lambda n: "manual" if n == "REGLENS_AI_PROVIDER" else "fake"), \
             patch.object(ai_assist, "_call_model") as call:
            result = ai_assist.draft_case(case, self.articles)
        self.assertEqual(result["mode"], "manual")
        call.assert_not_called()

    def test_valid_response_and_cache(self):
        case = self.cases[0]
        with patch.object(ai_assist, "_setting", side_effect=lambda n: "fake" if n == "ANTHROPIC_API_KEY" else ""), \
             patch.object(ai_assist, "_call_model", return_value=("fake-model", self._fake(case))) as call:
            result = ai_assist.draft_case(case, self.articles)
            self.assertEqual(result["mode"], "api")
            self.assertTrue(result["citations_verified"])
            self.assertTrue(result["proposed_text"].startswith("DRAFT"))
            cached = ai_assist.draft_case(case, self.articles)
            self.assertEqual(cached["mode"], "cached")
            self.assertEqual(call.call_count, 1)
            altered = copy.deepcopy(case)
            altered["reason"] += " changed"
            ai_assist.draft_case(altered, self.articles)
            self.assertEqual(call.call_count, 2)

    def test_invented_quote_flagged(self):
        case = self.cases[0]
        with patch.object(ai_assist, "_setting", side_effect=lambda n: "fake" if n == "ANTHROPIC_API_KEY" else ""), \
             patch.object(ai_assist, "_call_model", return_value=("fake-model", self._fake(case, "invented quotation"))):
            result = ai_assist.draft_case(case, self.articles)
        self.assertFalse(result["citations_verified"])
        self.assertEqual(result["unverified"][0]["reason"], "quote not found exactly")

    def test_invalid_json_and_timeout_do_not_raise(self):
        case = self.cases[0]
        with patch.object(ai_assist, "_setting", side_effect=lambda n: "fake" if n == "ANTHROPIC_API_KEY" else ""), \
             patch.object(ai_assist, "_call_model", return_value=("fake-model", "not JSON")):
            self.assertEqual(ai_assist.draft_case(case, self.articles)["mode"], "error")
        with patch.object(ai_assist, "_setting", side_effect=lambda n: "fake" if n == "ANTHROPIC_API_KEY" else ""), \
             patch.object(ai_assist, "_call_model", side_effect=TimeoutError("timeout")):
            self.assertEqual(ai_assist.draft_case(case, self.articles)["mode"], "error")

    def test_source_objects_untouched_and_quote_check_exact(self):
        case = self.cases[0]
        original = copy.deepcopy(self.articles)
        place = case["places"][1]
        self.assertIn("\n", place["quote"])
        draft = {"citations": [{"article_id": place["article_id"],
                                "quote": place["quote"].replace("\n", " ")}]}
        self.assertFalse(ai_assist.verify_draft(draft, self.articles)["citations_verified"])
        self.assertEqual(self.articles, original)
        self.assertNotIn("citations_verified", draft)


if __name__ == "__main__":
    unittest.main()
