"""Prepare and score DET-4's 20-case review.

Run `python tools/scorecard.py --init` once, then fill reviewer_1 in
docs/hand_check.csv. A second independent review is optional. Run
`python tools/scorecard.py --md` to update data/scorecard.json.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "data/cases.json"
ARTICLES = ROOT / "data/articles.json"
DEMOS = ROOT / "data/mock_cases.json"
SHEET = ROOT / "docs/hand_check.csv"
EVIDENCE = ROOT / "docs/hand_check_evidence.md"
SCORE = ROOT / "data/scorecard.json"
SEED = 20261130
LABELS = {"action correct", "action wrong", "not a real case"}
QUOTAS = {"definitions": 3, "requirements": 5, "obligations": 3,
          "references": 3, "other": 2}
HEADERS = ["case_id", "lane", "title", "recommended_action", "proposed_home",
           "places_with_pdf_pages", "source_quotes_verified", "reviewer_1", "reviewer_1_label",
           "reviewer_1_reason", "reviewer_2", "reviewer_2_label", "reviewer_2_reason",
           "consensus_label", "consensus_reason"]


def select_cases(cases: list[dict], demos: list[dict]) -> list[dict]:
    by_id = {case["id"]: case for case in cases}
    first = [by_id[demo["id"]] for demo in demos[:4] if demo["id"] in by_id]
    if len(first) != 4:
        raise ValueError("The four demo case IDs must exist in data/cases.json")
    seen = {case["id"] for case in first}
    rng = random.Random(SEED)
    selected = list(first)
    for lane, count in QUOTAS.items():
        pool = sorted((case for case in cases if case["id"] not in seen and case.get("lane") == lane),
                      key=lambda case: case["id"])
        if len(pool) < count:
            raise ValueError(f"Not enough {lane} cases for the fixed sample")
        picks = rng.sample(pool, count)
        selected.extend(picks)
        seen.update(case["id"] for case in picks)
    return selected


def _source_check(case: dict, by_article: dict) -> bool:
    places = case.get("places") or []
    return bool(places) and all(
        (article := by_article.get(place.get("article_id")))
        and place.get("quote") and place["quote"] in article.get("text", "")
        and (place.get("page") is None or article.get("page") is None
             or place["page"] == article["page"])
        for place in places)


def initialize() -> None:
    if SHEET.exists():
        raise FileExistsError(f"Review sheet already exists; refusing to overwrite {SHEET}")
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    demos = json.loads(DEMOS.read_text(encoding="utf-8"))
    articles = {a["id"]: a for a in json.loads(ARTICLES.read_text(encoding="utf-8"))}
    selected = select_cases(cases, demos)
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    with SHEET.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=HEADERS)
        writer.writeheader()
        for case in selected:
            writer.writerow({
                "case_id": case["id"], "lane": case.get("lane", ""),
                "title": case.get("title", ""), "recommended_action": case.get("action", ""),
                "proposed_home": case.get("home", ""),
                "places_with_pdf_pages": "; ".join(
                    f"{p.get('article_id')} (PDF p. {p.get('page', '?')})" for p in case.get("places") or []),
                "source_quotes_verified": "yes" if _source_check(case, articles) else "no",
            })
    lines = ["# DET-4 source evidence", "",
             "Fixed sample: four demo cases, then 16 cases selected across lanes with seed 20261130.",
             "These are source quotations and tool recommendations for human review. "
             "Exact-quote verification does not establish that the case or action is legally correct.", "",
             "Inspect the full provision and fill `reviewer_1`, `reviewer_1_label`, and "
             "`reviewer_1_reason` in `docs/hand_check.csv`. Use exactly `action correct`, "
             "`action wrong`, or `not a real case`. A second independent reviewer may fill "
             "the `reviewer_2` fields; disagreements then need a consensus label and reason. "
             "Run `python tools/scorecard.py --md` after all 20 cases are reviewed.", "",
             "Mark `action correct` when the case is real and the recommended action is supported; "
             "`action wrong` when the case is real but the action should differ; and `not a real case` "
             "when the cited provisions do not establish the alleged duplication, overlap, conflict, "
             "or reference problem. State the source-based reason in one line.", ""]
    for number, case in enumerate(selected, 1):
        lines.extend([f"## {number}. {case.get('title') or case['id']}", "",
                      f"Case: `{case['id']}`", "",
                      f"Lane: {case.get('lane')}", "",
                      f"Tool action: `{case.get('action')}`", "",
                      f"Proposed home: `{case.get('home')}`", "",
                      f"Tool reason: {case.get('reason', '')}", ""])
        for place in case.get("places") or []:
            lines.extend([f"### {place.get('article_id')} · PDF p. {place.get('page', '?')}", "",
                          "```text", place.get("quote", ""), "```", ""])
    EVIDENCE.write_text("\n".join(lines), encoding="utf-8")
    print(f"Created {SHEET} with four demo cases and 16 fixed-seed cases across all lanes.")


def score() -> tuple[dict, list[str]]:
    with SHEET.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    cases = {case["id"]: case for case in json.loads(CASES.read_text(encoding="utf-8"))}
    articles = {article["id"]: article for article in json.loads(ARTICLES.read_text(encoding="utf-8"))}
    expected = [case["id"] for case in select_cases(list(cases.values()),
                    json.loads(DEMOS.read_text(encoding="utf-8")))]
    if len(rows) != 20 or [row["case_id"] for row in rows] != expected:
        raise ValueError("Review rows differ from the fixed 20-case sample")
    pending = []
    final = []
    reviewers = set()
    second_reviews = 0
    for row in rows:
        cid = row["case_id"]
        case = cases[cid]
        if (row["recommended_action"] != case.get("action")
                or row["proposed_home"] != case.get("home")
                or row["title"] != case.get("title")
                or row["source_quotes_verified"] != ("yes" if _source_check(case, articles) else "no")):
            raise ValueError(f"Case evidence changed for {cid}; regenerate the review sheet")
        names = [row[f"reviewer_{i}"].strip() for i in (1, 2)]
        labels = [row[f"reviewer_{i}_label"].strip().lower() for i in (1, 2)]
        reasons = [row[f"reviewer_{i}_reason"].strip() for i in (1, 2)]
        if not names[0] and not any(labels + reasons + [names[1]]):
            pending.append(cid)
            continue
        if not names[0] or labels[0] not in LABELS or not reasons[0]:
            raise ValueError(f"First reviewer needs a name, valid label, and one-line reason for {cid}")
        reviewers.add(names[0])
        consensus = row["consensus_label"].strip().lower()
        if any([names[1], labels[1], reasons[1]]):
            if (not names[1] or names[0].casefold() == names[1].casefold()
                    or labels[1] not in LABELS or not reasons[1]):
                raise ValueError(f"Second review must be complete and independent for {cid}")
            reviewers.add(names[1])
            second_reviews += 1
            if labels[0] == labels[1]:
                if consensus and consensus != labels[0]:
                    raise ValueError(f"Consensus conflicts with agreeing reviewers for {cid}")
                consensus = labels[0]
            elif consensus not in LABELS or not row["consensus_reason"].strip():
                raise ValueError(f"Disagreement needs a consensus label and reason for {cid}")
        elif consensus or row["consensus_reason"].strip():
            raise ValueError(f"Consensus fields require a second review for {cid}")
        else:
            consensus = labels[0]
        final.append(consensus)
    counts = Counter(final)
    result = {"sample_size": 20, "reviewed": len(final), "pending": len(pending),
              "sampling_seed": SEED, "reviewers": sorted(reviewers),
              "review_method": ("two independent reviewers" if second_reviews == len(final)
                                else "single reviewer" if second_reviews == 0
                                else "mixed single and two reviewer"),
              "second_reviews": second_reviews,
              "action_correct": counts["action correct"], "action_wrong": counts["action wrong"],
              "not_real_case": counts["not a real case"]}
    return result, pending


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init", action="store_true", help="create the fixed review sheet once")
    parser.add_argument("--md", action="store_true", help="print the human review summary")
    args = parser.parse_args()
    if args.init:
        initialize()
    result, pending = score()
    if pending:
        print(f"DET-4 pending: {len(pending)} of 20 cases still need a human review.")
        return 0
    document = json.loads(SCORE.read_text(encoding="utf-8")) if SCORE.exists() else {}
    document["det4"] = result
    SCORE.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.md:
        print(f"{result['review_method'].capitalize()} assessment of 20 cases: "
              f"{result['action_correct']} correct actions, "
              f"{result['action_wrong']} wrong actions, {result['not_real_case']} not real cases. "
              f"Second reviews: {result['second_reviews']}.")
    else:
        print("DET-4 review complete; data/scorecard.json updated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
