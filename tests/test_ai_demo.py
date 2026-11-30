"""Validate the frozen AI-3 outputs against the current real corpus."""
import json
from pathlib import Path
import unittest

import ai_assist


ROOT = Path(__file__).resolve().parents[1]


class AiDemoOutputsTests(unittest.TestCase):
    def test_examples_scorecard_and_citations_match(self):
        articles = json.loads((ROOT / "data/articles.json").read_text(encoding="utf-8"))
        cases = {c["id"]: c for c in json.loads((ROOT / "data/cases.json").read_text(encoding="utf-8"))}
        score = json.loads((ROOT / "data/scorecard.json").read_text(encoding="utf-8"))["ai3"]
        cache = json.loads((ROOT / "data/ai_cases.json").read_text(encoding="utf-8"))
        examples = [json.loads(p.read_text(encoding="utf-8"))
                    for p in sorted((ROOT / "prompts/examples").glob("[0-9][0-9].json"))]
        self.assertEqual(len(examples), score["sample_size"])
        self.assertEqual(len(examples), 20)
        self.assertEqual(len({x["case_id"] for x in examples}), 20)
        agreement = 0
        verified = 0
        for example in examples:
            case = cases[example["case_id"]]
            agreement += example["recommend"]["action"] == case["action"]
            for kind in ("recommend", "unify_wording"):
                draft = example[kind]
                self.assertIn(draft["mode"], {"api", "cached"})
                self.assertEqual(draft["evidence_hash"], ai_assist._evidence_hash(case, articles, kind))
                self.assertEqual(ai_assist.verify_draft(draft, articles)["citations_verified"],
                                 draft["citations_verified"])
                verified += draft["citations_verified"]
                key = case["id"] if kind == "recommend" else f"{case['id']}::{kind}"
                self.assertIn(key, cache)
            if example["consistency_actions"]:
                self.assertEqual(len(example["consistency_actions"]), 3)
        self.assertEqual(verified, score["citations_verified"])
        self.assertEqual(agreement, score["agreement_count"])


if __name__ == "__main__":
    unittest.main()
