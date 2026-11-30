"""Prepare and score DET-4's independent 20-case team review.

Run `python tools/scorecard.py --init` once, then have two people fill the
reviewer columns in docs/hand_check.csv. Run `python tools/scorecard.py --md`
to validate the completed sheet and update data/scorecard.json.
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
             "These are source quotations and tool recommendations for two independent reviewers. "
             "Exact-quote verification does not establish that the case or action is legally correct.", "",
             "Each reviewer should inspect the full provision and fill their own name, label, and one-line "
             "reason in `docs/hand_check.csv` without copying the other review. Use exactly `action correct`, "
             "`action wrong`, or `not a real case`. If they disagree, discuss the source and fill "
             "`consensus_label` and `consensus_reason`. Then run `python tools/scorecard.py --md`.", ""]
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
        if not all(names) and not any(labels + reasons):
            pending.append(cid)
            continue
        if not all(names) or names[0].casefold() == names[1].casefold():
            raise ValueError(f"Two distinct reviewer names are required for {cid}")
        if any(label not in LABELS for label in labels) or not all(reasons):
            raise ValueError(f"Both reviewers need a valid label and one-line reason for {cid}")
        reviewers.update(names)
        consensus = row["consensus_label"].strip().lower()
        if labels[0] == labels[1]:
            if consensus and consensus != labels[0]:
                raise ValueError(f"Consensus conflicts with agreeing reviewers for {cid}")
            consensus = labels[0]
        elif consensus not in LABELS or not row["consensus_reason"].strip():
            raise ValueError(f"Disagreement needs a consensus label and reason for {cid}")
        final.append(consensus)
    counts = Counter(final)
    result = {"sample_size": 20, "reviewed": len(final), "pending": len(pending),
              "sampling_seed": SEED, "reviewers": sorted(reviewers),
              "action_correct": counts["action correct"], "action_wrong": counts["action wrong"],
              "not_real_case": counts["not a real case"]}
    return result, pending


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init", action="store_true", help="create the fixed review sheet once")
    parser.add_argument("--md", action="store_true", help="print the team review summary")
    args = parser.parse_args()
    if args.init:
        initialize()
    result, pending = score()
    if pending:
        print(f"DET-4 pending: {len(pending)} of 20 cases still need two independent human reviews.")
        return 0
    document = json.loads(SCORE.read_text(encoding="utf-8")) if SCORE.exists() else {}
    document["det4"] = result
    SCORE.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.md:
        print(f"Team review of 20 cases: {result['action_correct']} correct actions, "
              f"{result['action_wrong']} wrong actions, {result['not_real_case']} not real cases. "
              f"Two independent reviewers per case; disagreements adjudicated.")
    else:
        print("DET-4 review complete; data/scorecard.json updated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
