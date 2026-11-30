"""Exercise the case path in an isolated Streamlit working directory."""
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ["articles.json", "mock_articles.json", "mock_findings.json",
            "mock_cases.json", "mock_ai_cases.json"]


class CaseWorkbenchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.old_cwd = Path.cwd()
        self.addCleanup(lambda: os.chdir(self.old_cwd))
        self.folder = Path(self.tmp.name)
        (self.folder / "data").mkdir()
        for name in FIXTURES:
            shutil.copyfile(ROOT / "data" / name, self.folder / "data" / name)
        os.chdir(self.folder)
        self.app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
        self.assertFalse(self.app.exception)

    def _open(self, cid):
        self.app.button(key="open-case-" + cid).click().run()
        self.assertFalse(self.app.exception)

    def _submit(self, cid):
        self.app.button(key=f"FormSubmitter:case-decision-{cid}-Save decision").click().run()
        self.assertFalse(self.app.exception)

    def test_accept_modify_reject_and_export(self):
        apron = "case:definitions:apron"
        self._open(apron)
        self.app.text_input(key="case-reviewer-" + apron).set_value("Expert A")
        self._submit(apron)
        decisions = json.loads((self.folder / "data/decisions.json").read_text(encoding="utf-8"))
        self.assertEqual(decisions[apron]["decision"], "accepted")

        flood = "case:obligations:CAR-AGA-PART-ADR|CS ADR-DSN.M.750+CAR-AGA-PART-VFI|CS VPT-DSN.C.340"
        self._open(flood)
        self.app.radio(key="case-decision-choice-" + flood).set_value("rejected")
        self.app.text_input(key="case-reviewer-" + flood).set_value("Expert B")
        self._submit(flood)
        decisions = json.loads((self.folder / "data/decisions.json").read_text(encoding="utf-8"))
        self.assertNotIn(flood, decisions)
        self.app.text_area(key="case-note-" + flood).set_value("Different technical scope")
        self._submit(flood)
        decisions = json.loads((self.folder / "data/decisions.json").read_text(encoding="utf-8"))
        self.assertEqual(decisions[flood]["decision"], "rejected")

        self.app.radio(key="case-decision-choice-" + flood).set_value("modified")
        self.app.text_area(key="case-wording-" + flood).set_value("DRAFT - agreed floodlight wording")
        self._submit(flood)
        decisions = json.loads((self.folder / "data/decisions.json").read_text(encoding="utf-8"))
        self.assertEqual(decisions[flood]["decision"], "modified")
        self.assertEqual(decisions[flood]["final_text"], "DRAFT - agreed floodlight wording")

        next(b for b in self.app.button if b.label == "Build package").click().run()
        self.assertFalse(self.app.exception)
        self.assertGreater(len(self.app.session_state["package_zip"]), 1000)
        self.assertIn("RegLens", self.app.session_state["package_preview"])

    def test_offline_keeps_saved_draft_and_accepts_paste_back(self):
        apron = "case:definitions:apron"
        saved = json.loads((self.folder / "data/mock_ai_cases.json").read_text(encoding="utf-8"))[apron]
        env = {"REGLENS_AI_PROVIDER": "manual",
               "REGLENS_AI_CACHE": str(self.folder / "data" / "ai_cases.json")}
        old = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
                                 for k, v in old.items()])
        self._open(apron)
        self.app.button(key="case-ai-" + apron).click().run()
        self.assertFalse(self.app.exception)
        # The saved draft is still on screen, not replaced by the offline prompt.
        self.assertTrue(any("saved draft" in c.value for c in self.app.caption))
        self.assertTrue(any(saved["justification"][:40] in m.value for m in self.app.markdown))
        answer = {k: saved[k] for k in ("action", "justification", "proposed_text", "citations")
                  if k in saved}
        self.app.text_area(key="case-ai-paste-" + apron).set_value(json.dumps(answer)).run()
        self.app.button(key="case-ai-ingest-" + apron).click().run()
        self.assertFalse(self.app.exception)
        got = self.app.session_state["case-ai-result-" + apron]
        self.assertEqual(got["mode"], "pasted")
        self.assertTrue(got["citations_verified"])

    def test_ask_ai_requests_a_fresh_answer_and_shows_feedback(self):
        apron = "case:definitions:apron"
        saved = json.loads((self.folder / "data/mock_ai_cases.json").read_text(encoding="utf-8"))[apron]
        self._open(apron)
        with patch("ai_assist.draft_case", return_value={**saved, "mode": "api"}) as drafter:
            self.app.button(key="case-ai-" + apron).click().run()
        self.assertFalse(self.app.exception)
        self.assertTrue(drafter.call_args.kwargs["force"])
        self.assertTrue(any("A new AI draft is ready" in notice.value for notice in self.app.success))

    def test_apron_draft_flags_car_def(self):
        next(x for x in self.app.text_area if x.label == "Paste a new draft article").set_value(
            "'apron' means a defined area of an aerodrome intended to accommodate aircraft.").run()
        next(b for b in self.app.button if b.label == "Check draft").click().run()
        self.assertFalse(self.app.exception)
        self.assertTrue(any("Apron (APN)" in w.value for w in self.app.warning))


if __name__ == "__main__":
    unittest.main()
