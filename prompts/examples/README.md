# AI-3 checked examples

`01.json` through `20.json` contain Qwen recommendation and unified-wording drafts for a fixed selection of real `data/cases.json` cases. The five demo cases come first. `data/scorecard.json` records exact-citation verification, action agreement with the rule-based recommendation, and three independent action runs for each demo case.

These are **AI drafts for expert review**, not approved amendments. A passing citation check means the quoted text appears exactly in the loaded article; it does not establish that the proposed interpretation is legally correct.

To refresh after a corpus or case change, run `python tools/run_ai_demo.py --top 20` with the approved model endpoint configured in the local `.env`. The script reuses an example only when its case ID and evidence hashes still match.
