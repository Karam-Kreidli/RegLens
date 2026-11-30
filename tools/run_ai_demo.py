"""Generate and audit the real-text AI-3 demonstration set.

Run from the repository root: python tools/run_ai_demo.py --top 20
The API key is read by ai_assist from the local, ignored .env file.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ai_assist  # noqa: E402


def select_cases(cases: list[dict], demos: list[dict], limit: int) -> list[dict]:
    by_id = {case["id"]: case for case in cases}
    selected = [by_id[demo["id"]] for demo in demos if demo["id"] in by_id][:limit]
    seen = {case["id"] for case in selected}
    quotas = {"definitions": 5, "requirements": 7, "obligations": 3,
              "references": 3, "other": 2}
    counts = Counter(case.get("lane") for case in selected)
    remaining = sorted((case for case in cases if case["id"] not in seen),
                       key=lambda case: (not bool((case.get("extra") or {}).get("all_quotes_verified")),
                                         -float((case.get("extra") or {}).get("similarity") or 0),
                                         case["id"]))
    for case in remaining:
        lane = case.get("lane", "other")
        if len(selected) < limit and counts[lane] < quotas.get(lane, 0):
            selected.append(case)
            counts[lane] += 1
            seen.add(case["id"])
    if len(selected) < limit:
        selected.extend(case for case in remaining if case["id"] not in seen)
    return selected[:limit]


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top", type=int, default=20)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    cases = json.loads((ROOT / "data/cases.json").read_text(encoding="utf-8"))
    demos = json.loads((ROOT / "data/mock_cases.json").read_text(encoding="utf-8"))
    articles = json.loads((ROOT / "data/articles.json").read_text(encoding="utf-8"))
    chosen = select_cases(cases, demos, args.top)
    if args.dry_run:
        for case in chosen:
            print(case["id"], case["lane"], flush=True)
        return 0
    score_path = ROOT / "data/scorecard.json"
    score = json.loads(score_path.read_text(encoding="utf-8")) if score_path.exists() else {}
    output = []
    demo_ids = {case["id"] for case in demos}
    for index, case in enumerate(chosen, 1):
        cid = case["id"]
        print(f"[{index}/{len(chosen)}] {cid}", flush=True)
        example_path = ROOT / "prompts/examples" / f"{index:02d}.json"
        if example_path.is_file():
            previous = json.loads(example_path.read_text(encoding="utf-8"))
            if (previous.get("case_id") == cid
                    and all(previous.get(kind, {}).get("mode") in {"api", "cached"}
                            for kind in ("recommend", "unify_wording"))
                    and all(previous[kind].get("evidence_hash") == ai_assist._evidence_hash(case, articles, kind)
                            for kind in ("recommend", "unify_wording"))
                    and (cid not in demo_ids or len(previous.get("consistency_actions") or []) == 3)):
                output.append(previous)
                print("  reusing completed, checked example", flush=True)
                continue
        recommend = ai_assist.draft_case(case, articles)
        wording = ai_assist.draft_case(case, articles, "unify_wording")
        actions = []
        if cid in demo_ids:
            for trial in range(3):
                trial_result = ai_assist.draft_case(case, articles, force=True)
                actions.append(trial_result.get("action") if trial_result.get("mode") != "error" else None)
                print(f"  consistency {trial + 1}/3: {actions[-1] or 'error'}", flush=True)
        example = {"case_id": cid, "title": case.get("title"),
                   "tool_action": case.get("action"), "recommend": recommend,
                   "unify_wording": wording, "consistency_actions": actions}
        write_json(example_path, example)
        output.append(example)
        verified = sum(bool(d.get("citations_verified")) for item in output
                       for d in (item["recommend"], item["unify_wording"]))
        score["ai3"] = {
            "sample_size": len(output), "target": len(chosen),
            "drafts": 2 * len(output), "citations_verified": verified,
            "citations_flagged": 2 * len(output) - verified,
            "agreement_count": sum(item["recommend"].get("action") == item["tool_action"]
                                   for item in output if item["recommend"].get("mode") != "error"),
            "agreement_denominator": sum(item["recommend"].get("mode") != "error" for item in output),
            "demo_consistency": {item["case_id"]: {
                "actions": item["consistency_actions"],
                "same_action_3_of_3": len(item["consistency_actions"]) == 3
                and None not in item["consistency_actions"]
                and len(set(item["consistency_actions"])) == 1,
            } for item in output if item["case_id"] in demo_ids},
        }
        write_json(score_path, score)
        print(f"  recommend={recommend.get('mode')} verified={recommend.get('citations_verified')} "
              f"wording={wording.get('mode')} verified={wording.get('citations_verified')}", flush=True)
    if output:
        summary = score["ai3"]
        denominator = summary["agreement_denominator"]
        summary["agreement_percent"] = round(100 * summary["agreement_count"] / denominator, 1) if denominator else None
        summary["consistent_demo_cases"] = sum(item["same_action_3_of_3"]
                                                for item in summary["demo_consistency"].values())
        summary["model"] = ai_assist._setting("REGLENS_LLM_MODEL") or "auto-detected by endpoint"
        write_json(score_path, score)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
