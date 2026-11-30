"""The 60-second demo path on the frozen real data (APP-5): no model, no network.

Open the floodlights case → see quotes verified and the saved AI suggestion → Modify with a reason →
check a new draft from the example button → build the package. Runs in a copy of data/, so the
frozen decisions are never touched.
"""
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import time
import unittest

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
FLOOD = "case:obligations:CAR-AGA-PART-ADR|CS ADR-DSN.M.750+CAR-AGA-PART-VFI|CS VPT-DSN.C.340"
DATA_FILES = ["articles.json", "cases.json", "ai_cases.json", "decisions.json", "findings.json",
              "references.json", "similarity.json", "terms.json", "coverage.json", "mock_cases.json",
              "mock_ai_cases.json", "mock_articles.json", "mock_findings.json"]


def run_demo_path(folder: Path) -> dict:
    timings = {}
    t = time.time()
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120).run()
    timings["load"] = time.time() - t
    assert not at.exception, [e.value for e in at.exception]

    t = time.time()
    at.button(key="open-case-" + FLOOD).click().run()
    timings["open case"] = time.time() - t
    assert not at.exception, [e.value for e in at.exception]
    assert sum(s.value == "Verified in source" for s in at.success) >= 2
    assert any("AI" in m.value and ("agrees" in m.value or "different action" in m.value) for m in at.markdown)
    assert any("word for word" in s.value for s in at.success), "AI quotes not shown as verified"

    t = time.time()
    at.radio(key="case-decision-choice-" + FLOOD).set_value("modified")
    at.text_area(key="case-wording-" + FLOOD).set_value("DRAFT — floodlight location: 'shall' in both parts.")
    at.text_area(key="case-note-" + FLOOD).set_value("Same safety purpose; make both mandatory.")
    at.text_input(key="case-reviewer-" + FLOOD).set_value("Demo expert")
    at.button(key=f"FormSubmitter:case-decision-{FLOOD}-Save decision").click().run()
    timings["save decision"] = time.time() - t
    assert not at.exception, [e.value for e in at.exception]
    saved = json.loads((folder / "data/decisions.json").read_text(encoding="utf-8"))[FLOOD]
    assert saved["decision"] == "modified" and saved["reviewer"] == "Demo expert"

    t = time.time()
    next(b for b in at.button if b.label.startswith("Example: a works-safety")).click().run()
    next(b for b in at.button if b.label == "Check draft").click().run()
    timings["draft check"] = time.time() - t
    assert not at.exception, [e.value for e in at.exception]
    assert any("ADR.OPS.B.070" in w.value for w in at.warning), [w.value for w in at.warning]

    t = time.time()
    next(b for b in at.button if b.label == "Build package").click().run()
    timings["export"] = time.time() - t
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.session_state["package_zip"]) > 10000
    return timings


class DemoPathTests(unittest.TestCase):
    def test_demo_path_on_frozen_data(self):
        if not (ROOT / "data/cases.json").exists():
            self.skipTest("frozen data not present")
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "data").mkdir()
            for name in DATA_FILES:
                if (ROOT / "data" / name).exists():
                    shutil.copyfile(ROOT / "data" / name, folder / "data" / name)
            old_cwd, old_env = Path.cwd(), os.environ.get("REGLENS_AI_PROVIDER")
            os.chdir(folder)
            os.environ["REGLENS_AI_PROVIDER"] = "manual"
            try:
                timings = run_demo_path(folder)
            finally:
                os.chdir(old_cwd)
                if old_env is None:
                    os.environ.pop("REGLENS_AI_PROVIDER", None)
                else:
                    os.environ["REGLENS_AI_PROVIDER"] = old_env
            for step, seconds in timings.items():
                limit = 15 if step == "load" else 5
                self.assertLess(seconds, limit, f"{step} took {seconds:.1f} s")


if __name__ == "__main__":
    unittest.main()
