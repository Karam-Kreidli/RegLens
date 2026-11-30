"""Findings → cases: one recommended action per case, no AI (CORE-2, contract v3).

    python cases.py                      # data/findings.json → data/cases.json, prints counts
    python cases.py --stats              # counts only, writes nothing
    python cases.py --test               # self-test on fixtures + the 5 demo cases (if data present)

A case groups the findings an expert decides on together:
  definitions   one case per CAR-DEF term (every place that defines it again)
  requirements  repeated requirements: connected duplicate pairs; partial overlaps one pair each
  obligations   one case per same-requirement / different-obligation pair (shall vs should …)
  references    one case per article citing an old Part number or a document name that does not exist
  other         anything else (e.g. references to CARs that are not loaded): never dropped silently

Every action is a proposal; the expert changes action, home and wording in the case card.
Official text is never edited. Quotes are copied from findings and re-checked against articles.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"

DEFAULTS = {
    "same_wording": 0.90,        # duplicate definition at/above → "Same wording"
    "cross_ref_min": 0.80,       # duplicate definition below this → harmonize_wording
    "item_repeat": 0.85,         # partial overlap whose quoted items are this close → repeated item
    "max_impact": 20,
}
# More general first: the home of a repeated requirement.
GENERALITY = ["CAR-BR", "CAR-DEF", "CAR-AGA-PART-ADR", "CAR-ADR", "CAR-AGA-PART-ACM",
              "CAR-AGA-PART-TRG", "CAR-AGA-PART-VFI"]
LANE_ORDER = ["definitions", "requirements", "obligations", "references", "other"]
DEMO_IDS = [
    "case:definitions:apron",
    "case:obligations:CAR-AGA-PART-ADR|CS ADR-DSN.M.750+CAR-AGA-PART-VFI|CS VPT-DSN.C.340",
    "case:requirements:CAR-AGA-PART-ACM|ACM.OPS.CERT.G.005+CAR-AGA-PART-ADR|ADR.OPS.B.070",
    "case:references:CAR-DEF|Aerodrome certificate",
    "case:definitions:apronmanagementservice",
]


# ----------------------------------------------------------------------------- display helpers
def term_key(term: str) -> str:
    """Same key as detect_similarity: drop '(ABBR)', lower-case, letters and digits only."""
    t = re.sub(r"\([^)]*\)", " ", term or "").lower()
    return "".join(re.findall(r"[^\W_]+", t))


def reg_name(reg: str) -> str:
    m = re.match(r"CAR-AGA-PART-(\w+)$", reg or "")
    return f"Part-{m.group(1)}" if m else (reg or "")


def _item(quote: str) -> str:
    m = re.match(r"\s*\(([0-9]{1,3}|[a-z]{1,2}|[ivx]{1,5})\)", quote or "")
    return f"({m.group(1)})" if m else ""


def cite(article_id: str, quote: str = "") -> str:
    """Plain citation: 'CAR-BR Art. 3(18)', 'Part-ADR ADR.OPS.B.070(c)', "CAR-DEF 'Apron (APN)'"."""
    reg, _, no = (article_id or "").partition("|")
    if reg == "CAR-DEF":
        return f"CAR-DEF '{no}'"
    if "(" in (no or ""):
        return f"{reg_name(reg)} {no}"
    if reg.startswith("CAR-AGA-PART-"):
        return f"{reg_name(reg)} {no}{_item(quote)}"
    if re.fullmatch(r"\d+[A-Za-z]?", no or ""):
        return f"{reg} Art. {no}{_item(quote)}"
    return f"{reg} {no}{_item(quote)}"


def _join(names: list[str]) -> str:
    names = [n for n in dict.fromkeys(names) if n]
    if not names:
        return ""
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _generality(article_id: str) -> tuple:
    reg, _, no = article_id.partition("|")
    rank = GENERALITY.index(reg) if reg in GENERALITY else len(GENERALITY)
    guidance = 1 if re.match(r"(AMC|GM)\d*\b", no) else 0      # binding text before AMC/GM
    return (rank, guidance, len(no), no)


def _clean_term(term: str) -> str:
    return (term or "").strip(" ‘’'\"“”")


def _norm(s: str) -> str:
    s = re.sub(r"^\s*\(([0-9]{1,3}|[a-z]{1,2}|[ivx]{1,5})\)\s*", "", s or "")
    return re.sub(r"\s+", " ", s).strip().lower()


# ----------------------------------------------------------------------------- case assembly
class _Builder:
    def __init__(self, articles: list[dict], config: dict):
        self.by_id = {a["id"]: a for a in articles}
        self.cfg = config

    def place(self, article_id: str, quote: str, role: str) -> dict:
        a = self.by_id.get(article_id) or {}
        ok = bool(quote) and quote in (a.get("text") or "")
        return {"article_id": article_id, "quote": quote, "page": a.get("page"), "role": role,
                "verified": ok}

    def title_of(self, article_id: str) -> str:
        return ((self.by_id.get(article_id) or {}).get("title") or "").strip()


def _evidence(f: dict, article_id: str) -> str:
    for e in f.get("evidence") or []:
        if e.get("article_id") == article_id:
            return e.get("quote") or ""
    return ""


def _dedupe_places(places: list[dict]) -> list[dict]:
    seen, out = set(), []
    for p in places:
        k = (p["article_id"], p["quote"])
        if k not in seen:
            seen.add(k)
            out.append(p)
    return out


def _definition_cases(findings, b: _Builder) -> list[dict]:
    groups = defaultdict(list)
    for f in findings:
        home = next((a for a in f["article_ids"] if a.startswith("CAR-DEF|")), None)
        if home:
            groups[home].append(f)
    cases = []
    for home, fs in groups.items():
        car_def_term = home.split("|", 1)[1]
        places = [b.place(home, _evidence(fs[0], home), "home")]
        local_terms, regs, sims, kinds = [], [], [], set()
        for f in sorted(fs, key=lambda f: _generality(next(a for a in f["article_ids"] if a != home))):
            other = next(a for a in f["article_ids"] if a != home)
            dup = f["type"] == "duplicate_definition"
            kinds.add("dup" if dup else "div")
            places.append(b.place(other, _evidence(f, other), "copy" if dup else "variant"))
            local_terms.append(_clean_term((f.get("extra") or {}).get("term")) or car_def_term)
            regs.append(other.split("|", 1)[0])
            sims.append(float((f.get("extra") or {}).get("similarity") or f.get("confidence") or 0))
        term = local_terms[0]
        copies = [p for p in places[1:]]
        where = _join([cite(p["article_id"], p["quote"]) for p in copies])
        if kinds == {"dup"}:
            low = min(sims)
            label = "Same wording" if low >= b.cfg["same_wording"] else "Same meaning, different words"
            if low >= b.cfg["cross_ref_min"]:
                action = "cross_reference"
                many = len(copies) > 1
                verb = ("repeat" if many else "repeats") if label == "Same wording" else \
                    f"give{'' if many else 's'} the same meaning as"
                reason = (f"{where} {verb} CAR-DEF '{car_def_term}'"
                          f"{' word for word' if label == 'Same wording' else ''}; keep one definition in "
                          f"CAR-DEF and refer to it instead of repeating it.")
            else:
                action = "harmonize_wording"
                reason = (f"{where} and CAR-DEF '{car_def_term}' define '{term}' with the same meaning in "
                          f"different words; align the wording on CAR-DEF, then refer to it.")
        elif kinds == {"div"}:
            label, action = "Different meaning", "keep_with_justification"
            reason = (f"{where} define{'s' if len(copies) == 1 else ''} '{term}' differently from CAR-DEF '{car_def_term}'; the local "
                      f"definition may intentionally override CAR-DEF: keep it and record why, or align it.")
        else:
            label, action = "Different meaning", "harmonize_wording"
            reason = (f"'{term}' is defined in CAR-DEF and again in {where}; some copies match CAR-DEF and "
                      f"some differ: align the differing ones or record why they differ, then refer to CAR-DEF.")
        cases.append({
            "id": f"case:definitions:{term_key(car_def_term) or term_key(term)}",
            "lane": "definitions",
            "title": f"'{term}' is defined in {_join([reg_name(r) for r in regs] + ['CAR-DEF'])}",
            "label": label, "places": _dedupe_places(places), "action": action, "home": home,
            "reason": reason, "impact": [], "finding_ids": [f["id"] for f in fs],
            "extra": {"term": term, "car_def_term": car_def_term,
                      "similarity": round(min(sims), 2) if sims else None},
        })
    return cases


def _requirement_cases(findings, b: _Builder) -> list[dict]:
    parent: dict[str, str] = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    dups = [f for f in findings if f["type"] == "duplicate_requirement"]
    for f in dups:
        a, c = f["article_ids"][:2]
        parent[find(a)] = find(c)
    comps = defaultdict(list)
    for f in dups:
        comps[find(f["article_ids"][0])].append(f)

    groups = [(fs, "dup") for fs in comps.values()]
    for f in findings:
        if f["type"] != "partial_overlap":
            continue
        a, c = f["article_ids"][:2]
        if a in parent and c in parent and find(a) == find(c):
            continue                                    # already inside a repeated-requirement case
        qa, qc = _evidence(f, a), _evidence(f, c)
        close = difflib.SequenceMatcher(None, _norm(qa), _norm(qc)).ratio()
        groups.append(([f], "item" if close >= b.cfg["item_repeat"] else "partial"))

    cases = []
    for fs, kind in groups:
        ids = sorted({a for f in fs for a in f["article_ids"]}, key=_generality)
        home = ids[0]
        quote_of = {}
        for f in fs:
            for a in f["article_ids"]:
                quote_of.setdefault(a, _evidence(f, a))
        regs = list(dict.fromkeys(a.split("|", 1)[0] for a in ids))
        others = [a for a in ids if a != home]
        place_role = "copy" if kind in ("dup", "item") else "variant"
        places = [b.place(home, quote_of[home], "home")] + [b.place(a, quote_of[a], place_role) for a in others]
        topic = b.title_of(home) or b.title_of(others[0])
        where = _join([cite(a, quote_of[a]) for a in others])
        home_c = cite(home, quote_of[home])
        if kind == "partial":
            label, action = "Partly repeated", "harmonize_wording"
            reason = (f"{where} and {home_c} share part of a requirement; align the shared wording and keep "
                      f"any difference in scope, or record why they differ.")
        elif len(regs) >= 3:
            label, action = "Repeated requirement", "move_to_common"
            reason = (f"The same requirement appears in {_join([reg_name(r) for r in regs])} ({home_c}, {where}); "
                      f"keep it once in a common place (proposed: {home_c}) and refer to it from the others.")
        else:
            label, action = "Repeated requirement", "cross_reference"
            same = " in the same document" if len(regs) == 1 else ""
            reason = (f"{where} repeat{'s' if len(others) == 1 else ''} the requirement of {home_c}{same}"
                      f"{' (both titled ' + repr(topic) + ')' if topic and all(b.title_of(a) == topic for a in others) else ''}; "
                      f"keep it in {home_c} and refer to it instead of repeating it.")
        names = _join([reg_name(r) for r in regs]) if len(regs) > 1 else f"{reg_name(regs[0])} (twice)"
        lead = "Partly repeated" if kind == "partial" else "Repeated"
        cases.append({
            "id": "case:requirements:" + "+".join(sorted(ids)),
            "lane": "requirements",
            "title": f"{lead} in {names}" + (f": {topic}" if topic else ""),
            "label": label, "places": _dedupe_places(places), "action": action, "home": home,
            "reason": reason, "impact": [], "finding_ids": [f["id"] for f in fs],
            "extra": {"similarity": round(max(float(f.get("confidence") or 0) for f in fs), 2),
                      "parts": regs, "kind": kind},
        })
    return cases


def _obligation_cases(findings, b: _Builder) -> list[dict]:
    cases = []
    for f in findings:
        ex = f.get("extra") or {}
        a, c = f["article_ids"][:2]
        modal = {a: ex.get("modal_a"), c: ex.get("modal_b")}
        ids = sorted([a, c], key=_generality)
        home, other = ids
        qa, qo = _evidence(f, home), _evidence(f, other)
        topic = b.title_of(home) or b.title_of(other)
        lab = f"Contradicts ({modal[home]} vs {modal[other]})"
        cases.append({
            "id": "case:obligations:" + "+".join(sorted([a, c])),
            "lane": "obligations",
            "title": (f"{topic}: " if topic else "") +
                     f"'{modal[home]}' in {reg_name(home.split('|')[0])}, '{modal[other]}' in {reg_name(other.split('|')[0])}",
            "label": "Contradicts (shall vs should)" if {modal[home], modal[other]} == {"shall", "should"} else lab,
            "places": [b.place(home, qa, "home"), b.place(other, qo, "variant")],
            "action": "harmonize_wording", "home": home,
            "reason": (f"{cite(home, qa)} states the requirement with '{modal[home]}'; {cite(other, qo)} states the "
                       f"same requirement with '{modal[other]}'. The expert decides which obligation is intended."),
            "impact": [], "finding_ids": [f["id"]],
            "extra": {"kind": "obligation_strength", "modal_a": modal[home], "modal_b": modal[other],
                      "similarity": round(float(ex.get("score") or f.get("confidence") or 0), 2)},
        })
    return cases


def _reference_cases(findings, b: _Builder) -> tuple[list[dict], list[dict]]:
    refs, other = defaultdict(list), defaultdict(list)
    for f in findings:
        kind = (f.get("extra") or {}).get("kind")
        aid = f["article_ids"][0]
        if f["type"] == "broken_reference" or kind == "old_part_reference":
            refs[aid].append(f)
        else:
            other[aid].append(f)
    cases = []
    for aid, fs in refs.items():
        places = _dedupe_places([b.place(aid, _evidence(f, aid), "copy") for f in fs])
        bits, extra = [], {"old_references": [], "current_documents": [], "cited": []}
        for f in fs:
            ex = f.get("extra") or {}
            if ex.get("kind") == "old_part_reference":
                docs = ex.get("current_documents") or []
                bits.append(f"'{ex.get('old_reference')}', which is now published as {_join(docs)}" if docs else
                            f"'{ex.get('old_reference')}', an old Part number that no longer identifies one document")
                extra["old_references"].append(ex.get("old_reference"))
                extra["current_documents"] += [d for d in docs if d not in extra["current_documents"]]
            else:
                sug = ex.get("suggested") or []
                bits.append(f"'{ex.get('cited')}', which is not a published name"
                            + (f" (the loaded document is {_join(sug)})" if sug else ""))
                extra["cited"].append(ex.get("cited"))
        first = fs[0].get("extra") or {}
        shown = first.get("old_reference") or first.get("cited")
        cases.append({
            "id": f"case:references:{aid}",
            "lane": "references",
            "title": f"{cite(aid)} cites '{shown}'" + (f" (+{len(fs) - 1} more)" if len(fs) > 1 else ""),
            "label": "Outdated reference", "places": places, "action": "correct_reference", "home": aid,
            "reason": f"{cite(aid)} refers to " + "; and to ".join(bits) +
                      "; the expert confirms which current document is meant and updates the reference.",
            "impact": [], "finding_ids": [f["id"] for f in fs], "extra": extra,
        })
    others = []
    for aid, fs in other.items():
        cited = [((f.get("extra") or {}).get("to_regulation") or "") for f in fs]
        others.append({
            "id": f"case:other:{aid}",
            "lane": "other",
            "title": f"{cite(aid)} cites {_join([c for c in cited if c]) or 'a regulation'} (not loaded)",
            "label": "Reference not checked",
            "places": _dedupe_places([b.place(aid, _evidence(f, aid), "copy") for f in fs]),
            "action": "keep_with_justification", "home": aid,
            "reason": (f"{cite(aid)} refers to {_join([c for c in cited if c]) or 'a regulation'}, "
                       f"{'which is' if len(set(cited)) == 1 else 'which are'} not in "
                       f"the loaded set; RegLens cannot check it. Keep it unless the expert knows the name is outdated."),
            "impact": [], "finding_ids": [f["id"] for f in fs], "extra": {"cited": cited},
        })
    return cases, others


def _add_impact(cases, findings, references, cfg, articles_by_id=None):
    """Other articles that cite a place's article, or that repeat it in a finding outside this case."""
    cited_by = defaultdict(set)
    for r in references or []:
        if r.get("resolved_id"):
            cited_by[r["resolved_id"]].add(r["from"])
    touches = defaultdict(set)
    for f in findings:
        for a in f["article_ids"]:
            touches[a].update(x for x in f["article_ids"] if x != a)
    defs = {k for k, a in (articles_by_id or {}).items() if a.get("is_definitions") or k.startswith("CAR-DEF|")}
    for c in cases:
        own = {p["article_id"] for p in c["places"]}
        imp = []
        for a in sorted(own):
            # A definitions article holds hundreds of terms: its other findings are not this case's impact.
            near = [] if a in defs else sorted(touches.get(a, ()))
            for x in sorted(cited_by.get(a, ())) + near:
                if x not in own and x not in imp:
                    imp.append(x)
        c["impact"] = imp[:cfg["max_impact"]]


def build_cases(findings: list[dict], articles: list[dict], config: dict | None = None,
                references: list[dict] | None = None) -> list[dict]:
    cfg = {**DEFAULTS, **(config or {})}
    b = _Builder(articles, cfg)
    by_lane = defaultdict(list)
    for f in findings:
        t, kind = f.get("type"), (f.get("extra") or {}).get("kind")
        if t in ("duplicate_definition", "divergent_definition"):
            by_lane["definitions"].append(f)
        elif t in ("duplicate_requirement", "partial_overlap"):
            by_lane["requirements"].append(f)
        elif t == "conflicting_values" and kind == "obligation_strength":
            by_lane["obligations"].append(f)
        elif t in ("broken_reference", "unverifiable_reference"):
            by_lane["references"].append(f)
        else:
            by_lane["leftover"].append(f)

    cases = _definition_cases(by_lane["definitions"], b)
    cases += _requirement_cases(by_lane["requirements"], b)
    cases += _obligation_cases(by_lane["obligations"], b)
    refs, others = _reference_cases(by_lane["references"], b)
    cases += refs + others
    for f in by_lane["leftover"]:                         # never drop a finding silently
        aid = f["article_ids"][0]
        cases.append({
            "id": f"case:other:{f['id']}", "lane": "other", "title": f.get("summary") or f["id"],
            "label": "Other", "places": [b.place(a, _evidence(f, a), "copy") for a in f["article_ids"]],
            "action": f.get("recommendation") if f.get("recommendation") in (
                "cross_reference", "move_to_common", "harmonize_wording", "keep_with_justification",
                "correct_reference") else "keep_with_justification",
            "home": aid, "reason": f.get("rationale") or f.get("summary") or "",
            "impact": [], "finding_ids": [f["id"]], "extra": dict(f.get("extra") or {}),
        })

    # Unique ids (two pair cases could collide only through odd ids; keep the first, suffix the rest)
    seen = Counter()
    for c in cases:
        seen[c["id"]] += 1
        if seen[c["id"]] > 1:
            c["id"] += f"#{seen[c['id']]}"
    _add_impact(cases, findings, references, cfg, b.by_id)
    for c in cases:
        c["extra"]["all_quotes_verified"] = all(p.get("verified") for p in c["places"])
        c["extra"]["pinned"] = c["id"] in DEMO_IDS

    def order(c):
        demo = DEMO_IDS.index(c["id"]) if c["id"] in DEMO_IDS else len(DEMO_IDS)
        return (LANE_ORDER.index(c["lane"]), demo, -len(c["places"]),
                -float(c["extra"].get("similarity") or 0), c["id"])
    return sorted(cases, key=order)


# ----------------------------------------------------------------------------- CLI / tests
def _load(name, default=None):
    p = DATA / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def stats(cases: list[dict]) -> str:
    lines = [f"{len(cases)} cases"]
    for lane in LANE_ORDER:
        lc = [c for c in cases if c["lane"] == lane]
        if lc:
            acts = Counter(c["action"] for c in lc)
            lines.append(f"  {lane:<13} {len(lc):>4}  " + ", ".join(f"{a} {n}" for a, n in acts.most_common()))
    bad = sum(not c["extra"]["all_quotes_verified"] for c in cases)
    lines.append(f"  quotes not verified in {bad} cases")
    return "\n".join(lines)


def _self_test() -> int:
    arts = [
        {"id": "CAR-DEF|Apron (APN)", "text": "A defined area for aircraft.", "page": 20, "title": ""},
        {"id": "CAR-BR|3", "text": "(18) ‘apron’ means a defined area for aircraft;", "page": 5, "title": ""},
        {"id": "CAR-AGA-PART-ADR|ADR.X.1", "text": "(c) a permit system is established;", "page": 1, "title": "Works"},
        {"id": "CAR-AGA-PART-VFI|VFI.X.1", "text": "(3) a permit system is established;", "page": 2, "title": "Works"},
        {"id": "CAR-AGA-PART-ACM|ACM.X.1", "text": "(a) a permit system is established;", "page": 3, "title": "Works"},
        {"id": "CAR-DEF|Aerodrome certificate", "text": "issued under Civil Aviation Regulation Part IX.", "page": 7, "title": ""},
    ]
    ev = lambda a, q: {"article_id": a, "quote": q}
    F = [
        {"id": "d1", "type": "duplicate_definition", "article_ids": ["CAR-BR|3", "CAR-DEF|Apron (APN)"],
         "evidence": [ev("CAR-BR|3", "(18) ‘apron’ means a defined area for aircraft;"),
                      ev("CAR-DEF|Apron (APN)", "A defined area for aircraft.")],
         "confidence": .83, "extra": {"term": "apron", "similarity": .83}},
        {"id": "r1", "type": "duplicate_requirement", "article_ids": ["CAR-AGA-PART-VFI|VFI.X.1", "CAR-AGA-PART-ADR|ADR.X.1"],
         "evidence": [ev("CAR-AGA-PART-VFI|VFI.X.1", "(3) a permit system is established;"),
                      ev("CAR-AGA-PART-ADR|ADR.X.1", "(c) a permit system is established;")], "confidence": .95, "extra": {}},
        {"id": "r2", "type": "duplicate_requirement", "article_ids": ["CAR-AGA-PART-ACM|ACM.X.1", "CAR-AGA-PART-VFI|VFI.X.1"],
         "evidence": [ev("CAR-AGA-PART-ACM|ACM.X.1", "(a) a permit system is established;"),
                      ev("CAR-AGA-PART-VFI|VFI.X.1", "(3) a permit system is established;")], "confidence": .95, "extra": {}},
        {"id": "o1", "type": "unverifiable_reference", "article_ids": ["CAR-DEF|Aerodrome certificate"],
         "evidence": [ev("CAR-DEF|Aerodrome certificate", "issued under Civil Aviation Regulation Part IX.")],
         "extra": {"kind": "old_part_reference", "old_reference": "Civil Aviation Regulation Part IX",
                   "current_documents": ["CAR-ADR", "CAR-AGA-PART-ADR"]}},
        {"id": "x1", "type": "something_new", "article_ids": ["CAR-BR|3"], "evidence": [], "extra": {}},
    ]
    C = {c["id"]: c for c in build_cases(F, arts)}
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("PASS " if cond else "FAIL ") + msg)
        ok &= bool(cond)

    ap = C.get("case:definitions:apron")
    check(ap and ap["action"] == "cross_reference" and ap["home"] == "CAR-DEF|Apron (APN)", "apron → cross_reference to CAR-DEF")
    check(ap and ap["label"] == "Same meaning, different words", "apron label")
    check(ap and "CAR-BR Art. 3(18)" in ap["reason"], "reason cites CAR-BR Art. 3(18)")
    rq = [c for c in C.values() if c["lane"] == "requirements"]
    check(len(rq) == 1 and rq[0]["action"] == "move_to_common" and rq[0]["home"] == "CAR-AGA-PART-ADR|ADR.X.1",
          "3 parts → one move_to_common case, home Part-ADR")
    rf = C.get("case:references:CAR-DEF|Aerodrome certificate")
    check(rf and rf["action"] == "correct_reference" and "CAR-ADR" in rf["reason"], "Part IX → correct_reference")
    check(any(c["lane"] == "other" and c["finding_ids"] == ["x1"] for c in C.values()), "unknown finding kept in 'other'")
    check(all(c["extra"]["all_quotes_verified"] for c in C.values() if c["lane"] != "other"), "quotes verified")

    findings, articles = _load("findings.json"), _load("articles.json")
    if findings and articles:
        real = {c["id"]: c for c in build_cases(findings, articles, references=_load("references.json"))}
        for m in _load("mock_cases.json", []):
            r = real.get(m["id"])
            check(r is not None and r["action"] == m["action"] and r["home"] == m["home"] and r["label"] == m["label"],
                  f"real run reproduces demo case {m['id'][:60]} ({m['action']}, {m['label']})"
                  + ("" if r else " — missing") + (f" got {r['action']}/{r['label']}/{r['home']}" if r and (
                      r['action'] != m['action'] or r['label'] != m['label'] or r['home'] != m['home']) else ""))
        check(sum(len(c["finding_ids"]) for c in real.values()) == len(findings), "every finding is in exactly one case")
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("findings", nargs="?", default=str(DATA / "findings.json"))
    ap.add_argument("--articles", default=str(DATA / "articles.json"))
    ap.add_argument("--references", default=str(DATA / "references.json"))
    ap.add_argument("--out", default=str(DATA / "cases.json"))
    ap.add_argument("--stats", action="store_true", help="print counts, write nothing")
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args(argv)
    if a.test:
        return _self_test()
    findings = json.loads(Path(a.findings).read_text(encoding="utf-8"))
    articles = json.loads(Path(a.articles).read_text(encoding="utf-8"))
    refs = json.loads(Path(a.references).read_text(encoding="utf-8")) if Path(a.references).exists() else []
    cases = build_cases(findings, articles, references=refs)
    print(stats(cases))
    if not a.stats:
        Path(a.out).write_text(json.dumps(cases, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
