#!/usr/bin/env bash
# Fresh clone → the demo runs from the frozen files: no pipeline run, no network, no model.
# Usage: tools/clean_clone_check.sh [repo-url-or-path] [ref]
set -euo pipefail
SRC="${1:-$(git rev-parse --show-toplevel)}"
REF="${2:-HEAD}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
git clone -q "$SRC" "$TMP/RegLens"
cd "$TMP/RegLens"
git checkout -q "$REF"
for f in articles cases findings references similarity terms coverage decisions; do
  test -s "data/$f.json" || { echo "FAIL missing data/$f.json"; exit 1; }
done
REGLENS_AI_PROVIDER=manual python - <<'PY'
import json, time
from streamlit.testing.v1 import AppTest
t = time.time()
at = AppTest.from_file("app.py", default_timeout=120).run()
assert not at.exception, [e.value for e in at.exception]
labels = [x.label for x in at.tabs]
assert any(l.startswith("Definitions (") and l != "Definitions (0)" for l in labels), labels
cid = "case:definitions:apron"
at.button(key="open-case-" + cid).click().run()
assert not at.exception, [e.value for e in at.exception]
print(f"PASS app loads frozen data in {time.time() - t:.1f} s; {labels[1]}; demo case opens")
PY
python -B -m unittest discover -s tests -p 'test_*.py' -q 2>&1 | tail -1
python cases.py --test | grep -c PASS | xargs -I{} echo "PASS cases self-test ({} checks)"
echo "PASS clean clone"
