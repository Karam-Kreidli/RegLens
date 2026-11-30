"""RegLens expert review screen (Streamlit).

Run:  streamlit run app.py
Works with only app.py + data/mock_*.json present. Switches to the real data files
(data/articles.json, data/findings.json, ...) automatically when they exist.
Official regulation text is shown read-only and is never modified.
"""
from __future__ import annotations

import difflib
import glob
import html
import io
import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import streamlit as st

import ui

# ---------------------------------------------------------------- optional modules
try:
    import ai_assist  # noqa: F401
except Exception:  # noqa: BLE001
    ai_assist = None
try:
    import detect_rules  # noqa: F401
except Exception:  # noqa: BLE001
    detect_rules = None
try:
    import detect_similarity  # noqa: F401
except Exception:  # noqa: BLE001
    detect_similarity = None

try:
    import package as review_package
except Exception:  # noqa: BLE001
    review_package = None

DATA = "data"
RAW = os.path.join(DATA, "raw")
P = {
    "articles": os.path.join(DATA, "articles.json"),
    "findings": os.path.join(DATA, "findings.json"),
    "references": os.path.join(DATA, "references.json"),
    "similarity": os.path.join(DATA, "similarity.json"),
    "terms": os.path.join(DATA, "terms.json"),
    "coverage": os.path.join(DATA, "coverage.json"),
    "evaluation": os.path.join(DATA, "evaluation.json"),
    "reviews": os.path.join(DATA, "reviews.json"),
    "mock_articles": os.path.join(DATA, "mock_articles.json"),
    "mock_findings": os.path.join(DATA, "mock_findings.json"),
    "cases": os.path.join(DATA, "cases.json"),
    "mock_cases": os.path.join(DATA, "mock_cases.json"),
    "decisions": os.path.join(DATA, "decisions.json"),
    "ai_cases": os.path.join(DATA, "ai_cases.json"),
    "mock_ai_cases": os.path.join(DATA, "mock_ai_cases.json"),
}

LABELS = {
    "types": {
        "conflicting_values": "Conflicting values",
        "duplicate_requirement": "Duplicate requirement",
        "partial_overlap": "Partial overlap",
        "duplicate_definition": "Duplicate definition",
        "divergent_definition": "Divergent definition",
        "definition_missing_from_def": "Definition missing from CAR-DEF",
        "broken_reference": "Broken reference",
        "unverifiable_reference": "Unverifiable reference",
        "icao_edition_issue": "ICAO edition issue",
    },
    "recommendations": {
        "move_to_common": "Move to common regulation",
        "cross_reference": "Cross-reference",
        "harmonize_wording": "Harmonize wording",
        "keep_with_justification": "Keep with justification",
        "correct_reference": "Correct reference",
    },
    "decisions": {"pending": "Pending", "accepted": "Accepted", "modified": "Modified", "rejected": "Rejected"},
}
RECS = list(LABELS["recommendations"])
DEF_TYPES = {"duplicate_definition", "divergent_definition", "definition_missing_from_def"}
SEV_RANK = {"high": 0, "medium": 1, "low": 2}
SEV_ICON = {"high": "🔴 High", "medium": "🟠 Medium", "low": "🟢 Low"}
PAGE_SIZE = 50
CONTEXT_CHARS = 600
LONG_TEXT = 2 * CONTEXT_CHARS + 400
MODAL_RE = re.compile(r"\b(shall|must|should|may)\b", re.IGNORECASE)

st.set_page_config(layout="wide", page_title="RegLens | Review workbench", initial_sidebar_state="collapsed")
st.markdown(
    """<style>
    mark{background:#ffe08a;color:inherit;padding:0 2px;border-radius:2px}
    .rl-modal{background:#c62828;color:#fff;font-weight:700;padding:0 3px;border-radius:3px}
    .rl-text{border:1px solid rgba(128,128,128,.35);border-radius:6px;padding:10px 12px;
             max-height:340px;overflow:auto;white-space:pre-wrap;line-height:1.55;font-size:15px}
    .rl-badge{display:inline-block;padding:2px 8px;border-radius:10px;font-size:13px;margin-right:6px;
              border:1px solid rgba(128,128,128,.45)}
    .rl-del{text-decoration:line-through;color:#c62828}
    .rl-add{font-weight:700;color:#1b7a3d}
    </style>""",
    unsafe_allow_html=True,
)
st.markdown(ui.CSS, unsafe_allow_html=True)
if "dark_mode" not in st.session_state:
    st.session_state["dark_mode"] = st.query_params.get("appearance") == "dark"


def remember_appearance():
    st.query_params["appearance"] = "dark" if st.session_state["dark_mode"] else "light"


def stretch(fn, *args, **kwargs):
    """Call a Streamlit element full-width on new and old Streamlit versions."""
    try:
        return fn(*args, width="stretch", **kwargs)
    except Exception:  # noqa: BLE001  (older Streamlit: width must be an int)
        return fn(*args, use_container_width=True, **kwargs)


# ---------------------------------------------------------------- loading (cached on file mtime)
def _mtime(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return None


@st.cache_resource(show_spinner=False, max_entries=16)
def _read_json(path, mtime):  # mtime is part of the cache key; result is read-only
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def load_json(path, default):
    m = _mtime(path)
    if m is None:
        return default
    try:
        return _read_json(path, m)
    except Exception as e:  # noqa: BLE001
        st.warning(f"Could not read {path}: {e}")
        return default


@st.cache_resource(show_spinner=False, max_entries=8)
def _index(articles_path, a_m, mock_path, m_m):
    by_id = {}
    for path in (mock_path, articles_path):
        if not path:
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                for a in json.load(fh):
                    if isinstance(a, dict) and a.get("id"):
                        by_id[a["id"]] = a
        except Exception:  # noqa: BLE001
            pass
    return by_id


def load_reviews():
    try:
        with open(P["reviews"], encoding="utf-8") as fh:
            r = json.load(fh)
            return r if isinstance(r, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def save_reviews(reviews):
    os.makedirs(DATA, exist_ok=True)
    tmp = P["reviews"] + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(reviews, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, P["reviews"])


def update_review(fid, **changes):
    all_r = load_reviews()
    cur = all_r.get(fid) or {"decision": "pending", "final_recommendation": None, "note": "", "reviewer": "",
                             "ai_draft": None, "timestamp": ""}
    cur.update(changes)
    all_r[fid] = cur
    save_reviews(all_r)


# ---------------------------------------------------------------- display helpers
def _split_id(aid):
    if aid and "|" in aid:
        return aid.split("|", 1)
    return aid or "", ""


def disp(aid, with_page=False):
    """Human label for an article id (contract v2 display format)."""
    if not aid:
        return ""
    a = BY_ID.get(aid) or {}
    reg = a.get("regulation") or _split_id(aid)[0]
    no = str(a.get("article_no") or _split_id(aid)[1] or "")
    kind = (a.get("extra") or {}).get("kind")
    reg = ui.short_reg(reg)
    if kind == "glossary_term" or reg == "CAR-DEF":
        label = f"{reg} ‘{no}’" if no else reg
    elif not no:
        label = reg
    elif re.match(r"[A-Za-z]", no):
        label = f"{reg} {no}"
    elif re.fullmatch(r"\d+(?:\.\d+)+", no):
        label = f"{reg} §{no}"
    else:
        label = f"{reg} Art. {no}"
    if with_page and a.get("page"):
        label += f", p. {a['page']}"
    return label


def disp_title(aid, with_page=False):
    a = BY_ID.get(aid) or {}
    t = a.get("title") or ""
    label = disp(aid, with_page)
    if t and (a.get("extra") or {}).get("kind") != "glossary_term" and t != a.get("article_no"):
        return f"{label}: {t}"
    return label


def reg_of(aid):
    a = BY_ID.get(aid) or {}
    return a.get("regulation") or _split_id(aid)[0]


def type_label(t):
    return LABELS["types"].get(t, t or "")


def rec_label(r):
    return LABELS["recommendations"].get(r, r or "")


def is_ar(text):
    letters = re.findall(r"[^\W\d_]", text or "")
    if not letters:
        return False
    ar = sum(1 for c in letters if "\u0600" <= c <= "\u06ff")
    return ar / len(letters) > 0.3


def finding_pairs(f):
    regs = sorted({reg_of(a) for a in f.get("article_ids", []) if a})
    if len(regs) == 1:
        return [f"{regs[0]} (within)"]
    return [f"{a} ↔ {b}" for a, b in itertools.combinations(regs, 2)]


def _spans(text, quotes):
    spans = []
    for q in quotes:
        q = (q or "").strip()
        if not q:
            continue
        start = 0
        while True:
            i = text.find(q, start)
            if i < 0:
                break
            spans.append((i, i + len(q)))
            start = i + len(q)
    spans.sort()
    merged = []
    for s, e in spans:
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))
    return merged


def _esc(s, modals):
    s = html.escape(s)
    if modals:
        s = MODAL_RE.sub(lambda m: f'<span class="rl-modal">{m.group(0)}</span>', s)
    return s


def highlight(text, quotes, modals=False, spans=None):
    """HTML-escape text and wrap every exact quote occurrence in <mark>."""
    text = text or ""
    spans = _spans(text, quotes) if spans is None else spans
    out, pos = [], 0
    for s, e in spans:
        out.append(_esc(text[pos:s], modals))
        out.append("<mark>" + _esc(text[s:e], modals) + "</mark>")
        pos = e
    out.append(_esc(text[pos:], modals))
    return "".join(out)


def _box(inner, rtl):
    attrs = 'dir="rtl" style="text-align:right"' if rtl else 'dir="ltr"'
    st.markdown(f'<div class="rl-text" {attrs}>{inner}</div>', unsafe_allow_html=True)


def text_box(text, lang, quotes=(), modals=False):
    """Read-only text with highlighted quotes. Long texts show only the context around the quote."""
    text = text or ""
    rtl = lang == "ar" or (lang is None and is_ar(text))
    spans = _spans(text, quotes)
    if len(text) <= LONG_TEXT:
        _box(highlight(text, quotes, modals, spans), rtl)
        return
    if spans:
        s0, e0 = spans[0][0], spans[-1][1]
        if e0 - s0 > 4 * CONTEXT_CHARS:  # quotes far apart: centre on the first one
            e0 = spans[0][1]
        a, b = max(0, s0 - CONTEXT_CHARS), min(len(text), e0 + CONTEXT_CHARS)
    else:
        a, b = 0, 2 * CONTEXT_CHARS
    part = text[a:b]
    sub = [(max(s, a) - a, min(e, b) - a) for s, e in spans if e > a and s < b]
    inner = ("… " if a > 0 else "") + highlight(part, (), modals, sub) + (" …" if b < len(text) else "")
    _box(inner, rtl)
    with st.expander(f"Full text ({len(text):,} characters)"):
        _box(highlight(text, quotes, modals, spans), rtl)


def word_diff(a, b):
    """Return (html_a, html_b): words only in a struck through, words only in b in bold."""
    wa, wb = (a or "").split(), (b or "").split()
    sm = difflib.SequenceMatcher(None, [w.lower() for w in wa], [w.lower() for w in wb], autojunk=False)
    out_a, out_b = [], []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        ta, tb = html.escape(" ".join(wa[i1:i2])), html.escape(" ".join(wb[j1:j2]))
        if op == "equal":
            out_a.append(ta)
            out_b.append(tb)
        else:
            if ta:
                out_a.append(f'<span class="rl-del">{ta}</span>')
            if tb:
                out_b.append(f'<span class="rl-add">{tb}</span>')
    return " ".join(out_a), " ".join(out_b)


def run_cmd(args):
    try:
        r = subprocess.run([sys.executable, *args], capture_output=True, text=True, timeout=900)
        return r.returncode, (r.stdout or "") + (("\n" + r.stderr) if r.stderr else "")
    except Exception as e:  # noqa: BLE001
        return 1, f"{type(e).__name__}: {e}"


def show_run(label, args):
    with st.spinner(f"{label}…"):
        code, out = run_cmd(args)
    st.session_state["last_run"] = (label, code, out)
    st.cache_resource.clear()


def short_id(fid):
    return fid if len(fid) <= 48 else fid[:45] + "…"


# ---------------------------------------------------------------- data
demo = st.session_state.get("demo", False)

real_articles = load_json(P["articles"], None)
mock_articles = load_json(P["mock_articles"], [])
if demo or not real_articles:
    articles = mock_articles or []
    articles_src = P["mock_articles"]
else:
    articles = real_articles
    articles_src = P["articles"]

findings = load_json(P["findings"], None)
findings_src = P["findings"]
if findings is None or (not findings and articles_src == P["mock_articles"]):
    # No real findings yet (or detectors not merged): show the mock findings for the demo.
    findings = load_json(P["mock_findings"], [])
    findings_src = P["mock_findings"]
if not isinstance(findings, list):
    findings = []
findings = [f for f in findings if isinstance(f, dict) and f.get("id")]
F_BY_ID = {f["id"]: f for f in findings}

# Lookup covers both real and mock articles, so a mismatched pair of files still displays.
BY_ID = _index(P["articles"] if real_articles else None, _mtime(P["articles"]),
               P["mock_articles"], _mtime(P["mock_articles"]))

references = load_json(P["references"], [])
similarity = load_json(P["similarity"], [])
terms = load_json(P["terms"], {})
coverage = load_json(P["coverage"], None)
evaluation = load_json(P["evaluation"], None)
reviews = load_reviews()

real_cases = load_json(P["cases"], None)
cases = real_cases if isinstance(real_cases, list) else load_json(P["mock_cases"], [])
cases = [c for c in cases if isinstance(c, dict) and c.get("id")]
case_src = P["cases"] if isinstance(real_cases, list) else P["mock_cases"]
decisions = load_json(P["decisions"], {})
if not isinstance(decisions, dict):
    decisions = {}
ai_cases = load_json(P["ai_cases"], {})
if not isinstance(ai_cases, dict):
    ai_cases = {}
sample_ai_cases = load_json(P["mock_ai_cases"], {})
if not isinstance(sample_ai_cases, dict):
    sample_ai_cases = {}
demo_case_ids = {c.get("id") for c in load_json(P["mock_cases"], []) if isinstance(c, dict)}


def save_decision(cid, record):
    """Write only the expert decision register, atomically."""
    os.makedirs(DATA, exist_ok=True)
    current = load_json(P["decisions"], {})
    if not isinstance(current, dict):
        current = {}
    current[cid] = record
    tmp = P["decisions"] + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(current, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, P["decisions"])
    st.cache_resource.clear()


def case_decision(cid):
    return decisions.get(cid, {}) or {}


def case_status(cid):
    return case_decision(cid).get("decision", "to review")


def status_of(fid):
    return (reviews.get(fid) or {}).get("decision", "pending")


# ---------------------------------------------------------------- header
st.markdown(ui.sign_array(Counter(c.get("lane") for c in cases), len(articles) if isinstance(articles, list) else 0,
                         len({a.get("regulation") for a in articles if isinstance(a, dict)})
                         if isinstance(articles, list) else 0,
                         compact=st.session_state.get("main_tab", "Overview") != "Overview"),
            unsafe_allow_html=True)
_, appearance_control = st.columns([8, 2], vertical_alignment="center")
with appearance_control:
    dark_mode = st.toggle("Dark mode", key="dark_mode", on_change=remember_appearance,
                          help="Switch the review workbench to a darker palette")
if dark_mode:
    st.markdown(ui.DARK_CSS, unsafe_allow_html=True)

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("Workspace")
    with st.expander("Data status"):
        for key in ["articles", "findings", "references", "similarity", "terms", "coverage"]:
            obj = load_json(P[key], None)
            n = len(obj) if hasattr(obj, "__len__") else "—"
            st.markdown(f"`{key}.json` · {n if obj is not None else 'not loaded'}")
        st.caption("Source: " + articles_src + " · Analysis: " + findings_src)
        if evaluation:
            st.caption("Expert benchmark: evaluation.json available")
        else:
            st.caption("Expert benchmark not run. It needs a separate expert_labels.csv file.")

    st.divider()
    st.subheader("Corpus")
    ups = st.file_uploader("Upload regulations", type=["pdf", "docx", "txt", "md"], accept_multiple_files=True)
    if ups and st.button("Save and analyse", type="primary"):
        os.makedirs(RAW, exist_ok=True)
        for u in ups:
            with open(os.path.join(RAW, os.path.basename(u.name)), "wb") as fh:
                fh.write(u.getbuffer())
        raw_files = [p for p in glob.glob(os.path.join(RAW, "*")) if not os.path.basename(p).startswith(".")]
        with st.spinner("Ingesting and analysing…"):
            code, out1 = run_cmd(["ingest.py", *raw_files])
            code2, out2 = run_cmd(["run_pipeline.py"])
        st.session_state["last_run"] = ("Ingest + analysis", code or code2, out1 + "\n" + out2)
        st.session_state["demo"] = False
        st.cache_resource.clear()
        st.rerun()

    if st.button("Re-run analysis"):
        show_run("Analysis", ["run_pipeline.py", "--mock"] if demo else ["run_pipeline.py"])
        st.rerun()
    new_demo = st.toggle("Use demo data", value=demo, help="Runs the pipeline on the fictional mock articles.")
    if new_demo != demo:
        st.session_state["demo"] = new_demo
        show_run("Analysis", ["run_pipeline.py", "--mock"] if new_demo else ["run_pipeline.py"])
        st.rerun()
    if "last_run" in st.session_state:
        label, code, out = st.session_state["last_run"]
        with st.expander(f"{label} output ({'ok' if code == 0 else 'check output'})"):
            st.code(out[-8000:] or "(no output)")

    st.divider()
    st.subheader("Filters")
    all_types = sorted({f.get("type", "") for f in findings})
    all_regs = sorted({reg_of(aid) for f in findings for aid in f.get("article_ids", [])})
    pair_counts = Counter(p for f in findings for p in finding_pairs(f))
    all_pairs = [p for p, _ in pair_counts.most_common()]
    f_types = st.multiselect("Type", all_types, format_func=type_label)
    f_sev = st.multiselect("Severity", ["high", "medium", "low"], default=["high", "medium"],
                           format_func=lambda s: SEV_ICON[s])
    f_regs = st.multiselect("Regulation", all_regs)
    f_pairs = st.multiselect("Regulation pair", all_pairs, format_func=lambda p: f"{p} ({pair_counts[p]})")
    f_status = st.multiselect("Review status", list(LABELS["decisions"]), format_func=LABELS["decisions"].get)
    f_text = st.text_input("Search summary and quotes")


def keep(f):
    if f_types and f.get("type") not in f_types:
        return False
    if f_sev and f.get("severity") not in f_sev:
        return False
    if f_regs and not any(reg_of(aid) in f_regs for aid in f.get("article_ids", [])):
        return False
    if f_pairs and not any(p in f_pairs for p in finding_pairs(f)):
        return False
    if f_status and status_of(f["id"]) not in f_status:
        return False
    if f_text:
        hay = (f.get("summary", "") + " " + " ".join(e.get("quote", "") for e in f.get("evidence", []))).lower()
        if f_text.lower() not in hay:
            return False
    return True


shown = sorted([f for f in findings if keep(f)],
               key=lambda f: (SEV_RANK.get(f.get("severity"), 9), f.get("type", ""),
                              -float(f.get("confidence") or 0), f["id"]))


# ---------------------------------------------------------------- overview data + export
def overview_matrix():
    cnt = Counter()
    for f in findings:
        for p in finding_pairs(f):
            cnt[(type_label(f.get("type")), p)] += 1
    if not cnt:
        return None
    df = pd.Series(cnt).unstack(fill_value=0)
    df = df[df.sum().sort_values(ascending=False).index]
    df.index.name = "Finding type"
    return df


def terms_df():
    if not isinstance(terms, dict) or not terms:
        return None
    rows = []
    for key, entries in terms.items():
        entries = entries or []
        ids = [e.get("article_id", "") for e in entries]
        name = next((e.get("term") for e in entries if e.get("term")), key)
        rows.append({
            "term": name,
            "defined in": ", ".join(disp(i) for i in ids),
            "count": len(ids),
            "in CAR-DEF": "yes" if any("DEF" in reg_of(i).upper() for i in ids) else "no",
        })
    return pd.DataFrame(rows).sort_values(["count", "term"], ascending=[False, True])


def findings_export_df():
    rows = []
    for f in findings:
        r = reviews.get(f["id"]) or {}
        draft = r.get("ai_draft") or {}
        ids = f.get("article_ids", [])
        row = {
            "id": f["id"], "severity": f.get("severity"), "type": type_label(f.get("type")),
            "articles": ", ".join(disp(a) for a in ids),
            "source files": ", ".join(dict.fromkeys(str((BY_ID.get(a) or {}).get("source_file") or "") for a in ids)),
            "pages": ", ".join(str((BY_ID.get(a) or {}).get("page") or "") for a in ids),
            "summary": f.get("summary", ""),
        }
        for i, ev in enumerate(f.get("evidence", []), 1):
            row[f"quote_{i}"] = f"[{disp(ev.get('article_id'))}] {ev.get('quote', '')}"
        row.update({
            "recommendation": rec_label(f.get("recommendation")), "rationale": f.get("rationale", ""),
            "quotes_verified": f.get("quotes_verified"),
            "ai_label": (f.get("extra") or {}).get("ai_label", ""),
            "decision": r.get("decision", "pending"),
            "final_recommendation": rec_label(r.get("final_recommendation", "")),
            "note": r.get("note", ""), "reviewer": r.get("reviewer", ""), "timestamp": r.get("timestamp", ""),
            "pinned": bool(r.get("pinned")),
            "ai_draft_en": draft.get("proposed_text_en", ""), "ai_draft_ar": draft.get("proposed_text_ar", ""),
        })
        rows.append(row)
    return pd.DataFrame(rows)


def excel_bytes(df):
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        df.to_excel(xw, sheet_name="Findings", index=False)
        ov = overview_matrix()
        if ov is not None:
            ov.to_excel(xw, sheet_name="Overview")
        tdf = terms_df()
        if tdf is not None and len(tdf):
            tdf.to_excel(xw, sheet_name="Terms", index=False)
        if evaluation:
            ev_rows = [{"metric": k, "value": json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v}
                       for k, v in evaluation.items()]
            pd.DataFrame(ev_rows).to_excel(xw, sheet_name="Evaluation", index=False)
    return buf.getvalue()


# ---------------------------------------------------------------- metrics + export row
def metrics_row():
    regs = {a.get("regulation") for a in articles if isinstance(a, dict)}
    sev_counts = Counter(f.get("severity") for f in findings)
    reviewed = sum(1 for f in findings if status_of(f["id"]) != "pending")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Regulations", len(regs))
    c2.metric("Articles", f"{len(articles):,}")
    c3.metric("Findings", f"{len(findings):,}")
    c3.caption(f"🔴 {sev_counts['high']} · 🟠 {sev_counts['medium']} · 🟢 {sev_counts['low']}")
    c4.metric("Reviewed", f"{(reviewed / len(findings) * 100) if findings else 0:.0f}%")


with st.sidebar:
    st.divider()
    st.subheader("Export")
    try:
        if st.button("Prepare Excel / CSV"):
            xdf = findings_export_df()
            st.session_state["export"] = (excel_bytes(xdf), xdf.to_csv(index=False).encode("utf-8-sig"),
                                          datetime.now().strftime("%Y%m%d-%H%M"))
        if "export" in st.session_state:
            xb, cb, stamp = st.session_state["export"]
            stretch(st.download_button, "⬇ Excel report", xb, file_name=f"reglens-report-{stamp}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            stretch(st.download_button, "⬇ CSV", cb, file_name=f"reglens-findings-{stamp}.csv", mime="text/csv")
            st.caption(f"Prepared {stamp}. Press again after new reviews.")
    except Exception as e:  # noqa: BLE001
        st.error(f"Export not available: {e}")

MAIN_TABS = ["Overview", "Cases to review", "Check a new draft", "Proposed structure", "Export package",
             "Technical details"]
tab_ov, tab_c, tab_d, tab_m, tab_p, tab_tech = st.tabs(MAIN_TABS, key="main_tab", on_change="rerun")


def open_case(cid):
    """Callback: open a case on the 'Cases to review' tab (runs before the next script run)."""
    st.session_state["open_case"] = cid
    st.session_state["main_tab"] = "Cases to review"


def show_more_cases(lane):
    key = f"case-visible-{lane}"
    st.session_state[key] = st.session_state.get(key, 20) + 20
with tab_tech:
    st.caption("Detector output and analysis views for the technical team. The expert works in the first four tabs.")
    tab_o, tab_f, tab_demo, tab_i, tab_t, tab_e = st.tabs(
        ["Overview", "Findings", "Demo", "Impact", "Terms", "Evaluation"])


LANES = [("definitions", "Definitions"), ("requirements", "Repeated requirements"),
         ("obligations", "Conflicting obligations"), ("references", "References"),
         ("other", "Not checked (other CARs)")]
ROLE_LABELS = {"home": "Proposed single source", "copy": "Repeats it", "variant": "Differs"}
DECISION_LABELS = {"accepted": "Accept", "modified": "Modify", "rejected": "Reject"}
STATUS_LABELS = {"to review": "To review", "accepted": "Accepted", "modified": "Modified", "rejected": "Rejected"}


def case_place_label(place):
    return disp(place.get("article_id"), True) if place.get("article_id") else "Unknown article"


def render_case(case):
    cid = case["id"]
    current = case_decision(cid)
    home = case.get("home", "")
    st.markdown(ui.card_head(case, disp(home) if "|" in str(home) else home), unsafe_allow_html=True)
    places = case.get("places") or []
    st.markdown(f'<div class="rl-h">Source text, side by side</div><div class="rl-sub">Highlighted: the passage '
                f'that repeats or differs. The quote and recorded page are checked against the loaded article.</div>',
                unsafe_allow_html=True)
    for start in range(0, len(places), 3):
        chunk = places[start:start + 3]
        cols = st.columns(len(chunk))
        for col, place in zip(cols, chunk):
            aid = place.get("article_id")
            a = BY_ID.get(aid)
            quote = place.get("quote") or ""
            valid = bool(a and quote and quote in a.get("text", "")
                         and (place.get("page") is None or a.get("page") is None or place["page"] == a["page"]))
            with col:
                with st.container(border=True, key=f"place-{cid}-{start}-{aid}"):
                    st.markdown(f"**{case_place_label(place)}**")
                    st.caption(f"{ROLE_LABELS.get(place.get('role'), place.get('role', 'place'))}, "
                               f"PDF page {place.get('page', 'unknown')}")
                    if valid:
                        st.success("Verified in source")
                    else:
                        st.error("Source quote needs checking")
                    text_box(a.get("text", "") if a else quote, a.get("lang") if a else None, [quote])
    affected = list(dict.fromkeys([p.get("article_id") for p in places if p.get("article_id")]
                                  + [x for x in case.get("impact") or [] if x]))
    st.markdown(f"**A change here touches {len(affected)} place{'s' if len(affected) != 1 else ''}**")
    st.caption(", ".join(disp(aid, True) for aid in affected) or "No linked places recorded")

    left, right = st.columns([7, 5], gap="medium")
    with left:
        ai_box = st.container(border=True, key="ai-panel")
    with right:
        decision_box = st.container(border=True, key="decision-panel")
    with ai_box:
        _render_ai(case, cid)
    with decision_box:
        _render_decision(case, cid, current)


def tidy(text):
    return ui.tidy_ids(text, BY_ID.keys())


def _render_ai(case, cid):
    st.markdown("#### AI suggestion — not approved")
    ai = ai_cases.get(cid) or (sample_ai_cases.get(cid) if case_src == P["mock_cases"] else None)
    if ai:
        st.caption("A saved draft is shown below. Use the button to request a new answer from the model.")
    if st.button("Ask AI or prepare a prompt", key=f"case-ai-{cid}"):
        if ai_assist and hasattr(ai_assist, "draft_case"):
            with st.spinner("Preparing the draft…"):
                result = ai_assist.draft_case(case, list(BY_ID.values()), force=True)
            st.session_state[f"case-ai-result-{cid}"] = result
            if result.get("mode") == "api":
                st.session_state[f"case-ai-feedback-{cid}"] = "A new AI draft is ready below."
                st.cache_resource.clear()
                st.rerun()


        else:
            st.error("The AI drafting module is unavailable.")
    fresh = st.session_state.get(f"case-ai-result-{cid}")
    feedback = st.session_state.pop(f"case-ai-feedback-{cid}", None)
    if feedback:
        st.success(feedback)
    prompt_text = ""
    if fresh and fresh.get("mode") in ("manual", "error"):
        # The model could not answer now. Keep the saved draft on screen (demo safety)
        # and offer the filled prompt + paste-back underneath.
        prompt_text = fresh.get("prompt", "")
        if fresh.get("mode") == "error":
            st.warning(f"The AI model did not answer ({fresh.get('error') or 'unavailable'}).")
        if ai:
            st.caption("Showing the saved draft instead.")
        else:
            ai = None
    elif fresh:
        ai = fresh
    if prompt_text or (fresh and fresh.get("mode") == "manual"):
        with st.expander("Use another approved assistant (copy prompt, paste answer)", expanded=not ai):
            st.caption("Copy this filled prompt into an approved assistant, then paste its answer below. "
                       "Citations are checked against the loaded articles.")
            st.code(prompt_text, language="markdown")
            pasted = st.text_area("Paste the assistant's answer", key=f"case-ai-paste-{cid}", height=160)
            if st.button("Check and save pasted answer", key=f"case-ai-ingest-{cid}",
                         disabled=not pasted.strip()):
                if ai_assist and hasattr(ai_assist, "ingest_response"):
                    got = ai_assist.ingest_response(case, list(BY_ID.values()), pasted)
                    if got.get("mode") == "error":
                        st.error(got.get("error") or "The pasted answer could not be read.")
                    else:
                        st.session_state[f"case-ai-result-{cid}"] = got
                        st.rerun()
                else:
                    st.error("The AI drafting module is unavailable.")
    if ai:
        if ai_assist and hasattr(ai_assist, "verify_draft"):
            ai = ai_assist.verify_draft(ai, list(BY_ID.values()))
        if ai.get("mode") == "manual":
            st.info("No AI draft yet: use the prompt above.")
        elif ai.get("mode") == "error":
            st.error(ai.get("error", "Draft unavailable"))
        else:
            if ai.get("model"):
                st.caption(f"Written by {ai['model']}. A draft for the expert, not a decision.")
            if ai.get("action"):
                agrees = ai.get("action") == case.get("action")
                st.markdown(ui.compare_signs(case.get("action"), ai.get("action")), unsafe_allow_html=True)
                st.markdown("**The AI agrees with RegLens.**" if agrees else
                            "**The AI suggests a different action.** The expert decides.")
            st.write(tidy(ai.get("justification") or "No justification supplied."))
            if ai.get("proposed_text"):
                st.markdown("**Proposed wording (DRAFT)**")
                st.write(tidy(ai["proposed_text"]))
            if ai.get("placement") and str(ai["placement"]).strip().upper() not in ("N/A", "NA", "NONE", "-"):
                st.write(f"Where it would live: {disp(ai['placement']) if '|' in str(ai['placement']) else tidy(ai['placement'])}")
            for change in ai.get("changes_per_place") or []:
                if isinstance(change, dict):
                    st.write(f"**{disp(change.get('article_id'))}:** {tidy(change.get('change', ''))}")
            for question in ai.get("expert_checks") or []:
                st.write(f"Expert check: {tidy(question)}")
            if ai.get("citations_verified"):
                st.success("Every AI quote was found word for word in the loaded articles")
            else:
                st.error("Some AI quotes were not found in the regulations: do not rely on this draft")
                with st.expander("Unverified citations"):
                    st.json(ai.get("unverified") or [])
    else:
        st.caption("No AI draft is available yet. The expert can still review the case.")



def _render_decision(case, cid, current):
    st.markdown("#### Expert decision")
    if current.get("decision"):
        st.info(f"Saved: {DECISION_LABELS.get(current['decision'], current['decision']).rstrip('e')}ed by "
                f"{current.get('reviewer') or 'an unnamed reviewer'}"
                + (f" on {str(current.get('timestamp'))[:10]}" if current.get('timestamp') else "")
                + (f". Reason: {current['note']}" if current.get("note") else "."))
    choices = ["accepted", "modified", "rejected"]
    selected = current.get("decision") if current.get("decision") in choices else "accepted"
    with st.form(f"case-decision-{cid}"):
        decision = st.radio("Decision", choices, index=choices.index(selected), horizontal=True,
                            format_func=lambda d: DECISION_LABELS.get(d, d),
                            key=f"case-decision-choice-{cid}")
        action = st.selectbox("Final action", RECS,
                              index=RECS.index(current.get("final_action") or case.get("action"))
                              if (current.get("final_action") or case.get("action")) in RECS else 0,
                              format_func=rec_label)
        home = st.text_input("Single source (where the one text should live)", value=current.get("final_home") or case.get("home") or "",
                             key=f"case-home-{cid}")
        wording = st.text_area("Final proposed wording (DRAFT)", value=current.get("final_text") or "",
                               key=f"case-wording-{cid}")
        note = st.text_area("Reason (required to reject)", value=current.get("note") or "",
                            key=f"case-note-{cid}")
        reviewer = st.text_input("Reviewer", value=current.get("reviewer") or st.session_state.get("case_reviewer", ""),
                                 key=f"case-reviewer-{cid}")
        pinned = bool(current.get("pinned"))
        submitted = st.form_submit_button("Save decision", type="primary")
        if submitted:
            if not reviewer.strip():
                st.error("Enter the reviewer name before saving.")
            elif decision == "rejected" and not note.strip():
                st.error("Explain why this case is rejected.")
            else:
                save_decision(cid, {
                    "decision": decision, "final_action": action, "final_home": home.strip(),
                    "final_text": wording.strip(), "note": note.strip(), "reviewer": reviewer.strip(),
                    "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "pinned": pinned,
                })
                st.session_state["case_reviewer"] = reviewer.strip()
                st.rerun()


@st.cache_resource(show_spinner=False)
def _draft_matrix(source_path, source_mtime):
    """Build once per corpus version; a draft never enters this index."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    corpus = load_json(source_path, [])
    corpus = [a for a in corpus if isinstance(a, dict) and a.get("id") and a.get("text")]
    vec = TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True,
                          max_features=100000)
    matrix = vec.fit_transform([(a.get("title") or "") + " " + a["text"][:6000] for a in corpus])
    return corpus, vec, matrix


def shared_phrases(draft, source, min_words=4):
    """Exact substrings of source that share a run of at least min_words words with the draft."""
    src = [(m.group(0).lower().strip(".,;:()"), m.start(), m.end()) for m in re.finditer(r"\S+", source or "")]
    dw = [w.lower().strip(".,;:()") for w in (draft or "").split()]
    sm = difflib.SequenceMatcher(None, dw, [w for w, _, _ in src], autojunk=False)
    return [source[src[blk.b][1]:src[blk.b + blk.size - 1][2]]
            for blk in sm.get_matching_blocks() if blk.size >= min_words]


def draft_matches(text):
    """Return fast, cautious candidates with a CAR-DEF term lookup."""
    source = articles_src if os.path.exists(articles_src) else P["mock_articles"]
    corpus, vec, matrix = _draft_matrix(source, _mtime(source))
    scores = (matrix @ vec.transform([text]).T).toarray().ravel()
    selected = set(scores.argsort()[-5:][::-1])
    exact_terms = set()
    term_match = re.search(r"[‘'\"]([^’'\"]{2,80})[’'\"]\s+means\b", text, re.I)
    if term_match:
        key = re.sub(r"[^a-z0-9]", "", term_match.group(1).lower())
        for i, a in enumerate(corpus):
            if a.get("regulation") == "CAR-DEF":
                title = re.sub(r"\s*\([A-Z0-9/-]+\)\s*$", "", a.get("title", ""))
                if re.sub(r"[^a-z0-9]", "", title.lower()) == key:
                    selected.add(i)
                    exact_terms.add(i)
    ranked = sorted((i for i in selected if scores[i] >= 0.25 or i in exact_terms),
                    key=lambda i: (i not in exact_terms, -scores[i]))
    return [(corpus[i], float(scores[i])) for i in ranked[:6]]


with tab_ov:
    if not cases:
        st.info("No cases yet. Run the analysis to create them, or switch on the sample cases.")
    else:
        live = [c for c in cases if c.get("lane") != "other"]
        st_counts = Counter(case_status(c["id"]) for c in live)
        st.markdown('<div class="rl-h">Start with the evidence</div><div class="rl-sub">'
                    'Open one of the prepared examples, or use Cases to review for the full queue.'
                    '</div>', unsafe_allow_html=True)
        left, right = st.columns([7, 5], gap="large")
        with left:
            starters = [c for c in cases if c["id"] in demo_case_ids] or live[:5]
            for case in starters[:3]:
                cols = st.columns([9, 2], gap="small", vertical_alignment="center")
                with cols[0]:
                    st.markdown(ui.starter(case), unsafe_allow_html=True)
                with cols[1]:
                    st.button("Open", key=f"start-case-{case['id']}",
                              on_click=open_case, args=(case["id"],))
            st.caption("More prepared examples are pinned at the top of the review queue.")
        with right:
            with st.container(border=True, key="overview-progress"):
                st.markdown('<div class="rl-h">Review progress</div>', unsafe_allow_html=True)
                st.markdown(ui.progress(st_counts, len(live)), unsafe_allow_html=True)
                if decisions and all("test" in str(d.get("reviewer", "")).lower()
                                     for d in decisions.values() if isinstance(d, dict)):
                    st.caption("The saved decisions in this demo are team test examples.")
            with st.container(border=True, key="overview-trust"):
                st.markdown('<div class="rl-h">Traceable evidence</div><div class="rl-sub">'
                            'Each case links to a regulation, article and recorded PDF page.'
                            '</div>', unsafe_allow_html=True)
                drafts = [d for d in ai_cases.values() if isinstance(d, dict)] if isinstance(ai_cases, dict) else []
                n_ok = sum(bool(d.get("citations_verified")) for d in drafts)
                rec_drafts = {k: d for k, d in (ai_cases or {}).items()
                              if isinstance(d, dict) and "::" not in k}
                by_case = {c["id"]: c for c in cases}
                agree = [d.get("action") == by_case[k].get("action")
                         for k, d in rec_drafts.items() if k in by_case]
                items = [(f"{len(findings):,}", "findings linked to exact loaded source text")]
                if drafts:
                    items.append((f"{n_ok} / {len(drafts)}", "AI quotations found in loaded articles"))
                if agree:
                    items.append((f"{sum(agree)} / {len(agree)}", "AI and detector actions agree"))
                st.markdown(ui.ledger(items), unsafe_allow_html=True)
                st.caption("Quote checks and agreement are not an expert accuracy score.")
        st.markdown('<div class="rl-h" style="margin-top:18px">Where documents intersect</div>'
                    '<div class="rl-sub">Candidate cases linking each document pair. A square on the diagonal '
                    'counts cases within one document.</div>', unsafe_allow_html=True)
        with st.container(border=True, key="overview-matrix"):
            try:
                st.altair_chart(ui.pair_matrix(live, dark=dark_mode), width="stretch")
            except Exception as exc:  # noqa: BLE001
                st.caption(f"Chart unavailable: {exc}")
            cov = [c for c in (coverage if isinstance(coverage, list) else [])
                   if isinstance(c, dict) and c.get("articles_a")]
            if cov:
                best = max(cov, key=lambda c: float(c.get("share_of_a_with_a_match") or 0))
                n_a = int(best.get("articles_a") or 0)
                x = round(float(best.get("share_of_a_with_a_match") or 0) * n_a)
                st.caption(f"{x:,} of {n_a:,} sections of {ui.short_reg(best.get('reg_a'))} "
                           f"have a near-copy in {ui.short_reg(best.get('reg_b'))}. "
                           "These are review leads, not confirmed amendments.")


with tab_c:
    if not cases:
        st.info("No cases yet. Run the analysis to create them, or switch on the sample cases.")
    else:
        active = next((c for c in cases if c["id"] == st.session_state.get("open_case")), None)
        if active:
            if st.button("Back to all cases", key="close-case"):
                st.session_state.pop("open_case", None)
                st.rerun()
            render_case(active)
            st.divider()
        st.markdown('<div class="rl-h">Review queue</div><div class="rl-sub">Each case brings together a '
                    'recommendation, the affected articles and exact quotes from loaded source text. '
                    'Open a case to accept, modify or reject the proposal.'
                    + ("" if case_src == P["cases"] else " Showing sample cases.") + '</div>',
                    unsafe_allow_html=True)
        c1, c2, c3, c4 = st.columns([3, 2, 2, 2])
        with c1:
            query = st.text_input("Search cases", key="case-search",
                                  placeholder="A term, article or regulation, e.g. apron or ADR.OPS.B.070"
                                  ).casefold().strip()
        with c2:
            action_filter = st.multiselect("Recommended action", RECS, format_func=rec_label, key="case-action-filter")
        with c3:
            regs = sorted({r for c in cases for r in (review_package.case_regulations(c) if review_package else [])})
            reg_filter = st.multiselect("Regulation", regs, format_func=ui.short_reg, key="case-reg-filter")
        with c4:
            status_filter = st.multiselect("Status", ["to review", "accepted", "modified", "rejected"],
                                           format_func=lambda s: STATUS_LABELS.get(s, s), key="case-status-filter")
        ordered = sorted(cases, key=lambda c: (not bool(case_decision(c["id"]).get("pinned")),
                                               c["id"] not in demo_case_ids))
        lane_tabs = st.tabs([f"{title} ({sum(c.get('lane') == lane for c in cases)})"
                             for lane, title in LANES])
        for (lane, title), lane_tab in zip(LANES, lane_tabs):
            with lane_tab:
                shown_cases = [c for c in ordered if c.get("lane", "other") == lane
                               and (not action_filter or c.get("action") in action_filter)
                               and (not status_filter or case_status(c["id"]) in status_filter)
                               and (not reg_filter or any(r in reg_filter for r in
                                    (review_package.case_regulations(c) if review_package else [])))
                               and (not query or query in (c.get("title", "") + " " + c.get("label", "")
                                   + " " + c.get("reason", "") + " "
                                   + " ".join(p.get("article_id", "") for p in c.get("places") or [])).casefold())]
                if not shown_cases:
                    st.caption("No cases match these filters. Clear a filter to see more.")
                visible_limit = st.session_state.get(f"case-visible-{lane}", 20)
                if shown_cases:
                    st.caption(f"Showing {min(visible_limit, len(shown_cases))} of {len(shown_cases)} cases")
                for case in shown_cases[:visible_limit]:
                    cols = st.columns([12, 1.3], gap="small", vertical_alignment="center")
                    with cols[0]:
                        st.markdown(ui.strip(case, case_status(case["id"]),
                                             is_open=bool(active and active["id"] == case["id"])),
                                    unsafe_allow_html=True)
                    with cols[1]:
                        st.button("Open", key=f"open-case-{case['id']}", on_click=open_case, args=(case["id"],))
                if len(shown_cases) > visible_limit:
                    st.button(f"Show 20 more ({len(shown_cases) - visible_limit} remaining)",
                              key=f"more-{lane}", on_click=show_more_cases, args=(lane,))


with tab_m:
    st.markdown('<div class="rl-h">Proposed structure</div><div class="rl-sub">For each '
                'case, where shared text could live and which places would refer to it instead of repeating it. '
                'A proposal only: no official regulation has been changed.</div>', unsafe_allow_html=True)
    if review_package and cases:
        metrics = review_package.map_metrics(cases, decisions)
        with st.container(border=True, key="structure-ledger"):
            items = [(f"{metrics['local_definitions_to_reference']:,}",
                      "local definitions would become a reference to CAR-DEF"),
                     (f"{metrics['requirements_kept_once']:,}",
                      "repeated requirements would be written once and referred to")]
            if metrics["new_car_def_terms"]:
                items.append((f"{metrics['new_car_def_terms']:,}", "terms would move into CAR-DEF"))
            st.markdown(ui.ledger(items), unsafe_allow_html=True)
        map_query = st.text_input("Search a term or requirement", key="map-search").casefold().strip()
        rows = review_package.single_source_rows(cases, decisions)
        rows = [r for r in rows if not map_query or map_query in
                (r["term_or_requirement"] + " " + r["all_places"]).casefold()]
        for lane, title in LANES:
            subset = [r for r in rows if r["lane"] == lane]
            if subset:
                st.markdown(f'<div class="rl-h" style="font-size:16px;margin-top:12px">{title}</div>',
                            unsafe_allow_html=True)
                table = pd.DataFrame(subset)[["term_or_requirement", "proposed_home",
                                               "referring_places", "proposed_action", "decision"]]
                table["proposed_home"] = [disp(h) if "|" in str(h) else h for h in table["proposed_home"]]
                table["referring_places"] = [tidy(x).replace(" ·", ",") for x in table["referring_places"]]
                table["proposed_action"] = [rec_label(a) for a in table["proposed_action"]]
                table["decision"] = [STATUS_LABELS.get(d, d) for d in table["decision"]]
                status_colors = {"To review": "#F1F3F1", "Accepted": "#E2F1E8",
                                 "Modified": "#E1EAF7", "Rejected": "#F8E1E5"}
                styled = table.style.map(lambda value: f"background-color: {status_colors.get(value, '#ffffff')}",
                                         subset=["decision"])
                stretch(st.dataframe, styled, hide_index=True, column_config={
                    "term_or_requirement": "Term or requirement", "proposed_home": "Single source",
                    "referring_places": "Would refer to it", "proposed_action": "Action",
                    "decision": "Expert decision"})
        if map_query:
            matched_articles = [a for a in articles if isinstance(a, dict) and map_query in
                                (a.get("title", "") + " " + a.get("text", "")).casefold()]
            st.markdown(f"**Term appears in {len(matched_articles)} loaded articles**")
            st.caption(", ".join(disp(a["id"], True) for a in matched_articles[:80])
                       + (" …" if len(matched_articles) > 80 else ""))
    else:
        st.info("The proposed map will appear when cases are available.")


with tab_p:
    st.markdown('<div class="rl-h">Proposal package</div><div class="rl-sub">An Excel decision register, '
                'a Word amendment-proposal memo (proposals only, with who approved each one) and the proposed '
                'structure, built from the expert\'s decisions.</div>', unsafe_allow_html=True)
    if not review_package:
        st.error("Package builder is unavailable.")
    elif st.button("Build package", disabled=not cases, type="primary"):
        try:
            with tempfile.TemporaryDirectory() as tmp_dir:
                export_ai = {**(sample_ai_cases if case_src == P["mock_cases"] else {}), **ai_cases}
                files = review_package.build_package(cases, decisions, export_ai, list(BY_ID.values()), tmp_dir)
                data = review_package.package_zip(files)
                from docx import Document
                memo_path = next(p for p in files if str(p).endswith("RegLens_proposal.docx"))
                memo = Document(memo_path)
                preview = "\n\n".join(p.text for p in memo.paragraphs[:12] if p.text)
            st.session_state["package_zip"] = data
            st.session_state["package_preview"] = preview
            # Rendering via LibreOffice can take several seconds (or time out).
            # Keep the export click responsive; show the memo opening immediately.
            st.session_state["package_page_image"] = None
        except Exception as exc:  # noqa: BLE001
            st.error(f"Package could not be built: {exc}")
    if st.session_state.get("package_zip"):
        st.download_button("Download package ZIP", st.session_state["package_zip"],
                           file_name="RegLens_consolidation_package.zip", mime="application/zip")
        if st.session_state.get("package_page_image"):
            st.markdown("**Memo first page**")
            st.image(st.session_state["package_page_image"])
        else:
            st.markdown('<div class="rl-h" style="font-size:16px;margin-top:10px">The memo opens like this</div>',
                        unsafe_allow_html=True)
            paras = [x for x in (st.session_state.get("package_preview", "") or "").split("\n\n") if x.strip()]
            st.markdown('<div class="rl-paper">' + "".join(
                f'<{"h3" if i == 0 else "p"}>{html.escape(tidy(x))}</{"h3" if i == 0 else "p"}>'
                for i, x in enumerate(paras)) + '</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------- finding detail
def render_ai_draft(d):
    st.warning("AI draft — not approved. Requires expert review.")
    mode = d.get("mode")
    if mode in ("manual", "error"):
        if mode == "error":
            st.caption(f"AI call failed: {d.get('error', '')}")
        else:
            st.caption("No API key set. Copy this prompt into any chat assistant:")
        st.code(d.get("prompt", ""), language="markdown")
        return
    if d.get("model"):
        st.caption(f"Model: {d['model']}")
    for key, lang, label in (("proposed_text_en", "en", "Proposed text (EN)"),
                             ("proposed_text_ar", "ar", "Proposed text (AR)"),
                             ("proposed_definition", None, "Proposed definition")):
        if d.get(key):
            st.markdown(f"**{label}**")
            text_box(d[key], lang)
    if d.get("placement"):
        st.markdown(f"**Placement:** {d['placement']}")
    if d.get("changes_to_official_text"):
        st.caption(f"Changes to official text: {d['changes_to_official_text']}")
    ch = d.get("changes") or []
    if ch:
        st.markdown("**Changes per article**")
        stretch(st.dataframe, pd.DataFrame([{"article": disp(c.get("article_id")), "action": c.get("action", ""),
                                             "new text": c.get("new_text", "")} for c in ch]), hide_index=True)
    qs = d.get("open_questions_for_expert") or d.get("questions_for_expert") or []
    if qs:
        st.markdown("**Open questions for the expert**")
        for q in qs:
            st.markdown(f"- {q}")
    qc = d.get("quotes_check")
    if qc is not None:
        if qc.get("all_verified"):
            st.success("✓ All AI-cited quotes found in the source text")
        else:
            st.error(f"⚠ Some AI-cited quotes were not found in the source: {qc.get('failed')}")


def render_definition_diff(f, quotes_by, ids):
    pair = [i for i in ids if quotes_by.get(i)][:2]
    if len(pair) < 2:
        return
    qa, qb = quotes_by[pair[0]][0], quotes_by[pair[1]][0]
    ha, hb = word_diff(qa, qb)
    st.markdown("**Definitions compared** (struck through: only on the left · bold: only on the right)")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"*{html.escape(disp(pair[0]))}*", unsafe_allow_html=True)
        _box(ha, is_ar(qa))
    with c2:
        st.markdown(f"*{html.escape(disp(pair[1]))}*", unsafe_allow_html=True)
        _box(hb, is_ar(qb))


def render_finding(f, ctx):
    fid = f["id"]
    k = f"{ctx}-{fid}"
    extra = f.get("extra") or {}
    modals = extra.get("kind") == "obligation_strength"
    st.subheader(f.get("summary") or fid)
    badges = [
        f'<span class="rl-badge">{html.escape(type_label(f.get("type")))}</span>',
        f'<span class="rl-badge">{SEV_ICON.get(f.get("severity"), html.escape(str(f.get("severity", ""))))}</span>',
        f'<span class="rl-badge">confidence {float(f.get("confidence") or 0):.2f}</span>',
        f'<span class="rl-badge">detector: {html.escape(str(f.get("detector", "")))}</span>',
    ]
    if modals:
        badges.append(f'<span class="rl-badge">shall vs should: {html.escape(str(extra.get("modal_a", "")))} / '
                      f'{html.escape(str(extra.get("modal_b", "")))}</span>')
    if extra.get("ai_label"):
        badges.append(f'<span class="rl-badge">AI second opinion: {html.escape(str(extra["ai_label"]))}</span>')
    st.markdown(" ".join(badges), unsafe_allow_html=True)
    if extra.get("ai_reason"):
        st.caption(f"AI reason: {extra['ai_reason']}")
    if f.get("quotes_verified"):
        st.success("✓ Quotes verified in source text")
    else:
        st.warning("⚠ Quote not found in source; check manually")

    r = reviews.get(fid) or {}
    pinned = bool(r.get("pinned"))
    new_pin = st.toggle("Pin for demo", value=pinned, key=f"pin-{k}")
    if new_pin != pinned:
        update_review(fid, pinned=new_pin, pinned_at=datetime.now(timezone.utc).isoformat() if new_pin else None)
        st.rerun()

    ids = list(f.get("article_ids") or [])
    quotes_by = {}
    for ev in f.get("evidence", []):
        quotes_by.setdefault(ev.get("article_id"), []).append(ev.get("quote", ""))
    for aid in quotes_by:
        if aid not in ids:
            ids.append(aid)

    def article_col(aid):
        a = BY_ID.get(aid)
        if not a:
            st.markdown(f"**{html.escape(disp(aid))}**")
            st.caption("Article not found in the loaded articles.")
            for q in quotes_by.get(aid, []):
                text_box(q, None, [q], modals)
            return
        src = " · ".join(x for x in [str(a.get("source_file") or ""), f"p. {a['page']}" if a.get("page") else ""] if x)
        if (a.get("extra") or {}).get("kind") == "glossary_term":
            st.markdown(f"**{html.escape(a.get('regulation', ''))} · term “{html.escape(str(a.get('article_no')))}”**")
            st.markdown(f"**{html.escape(str(a.get('title') or a.get('article_no')))}**")
            text_box(a.get("text", ""), a.get("lang"), quotes_by.get(aid, []), modals)
            icao = (a.get("extra") or {}).get("icao_source")
            st.caption(" · ".join(x for x in [f"ICAO source: {icao}" if icao else "", src] if x))
            return
        st.markdown(f"**{html.escape(disp_title(aid))}**")
        if src:
            st.caption(src)
        text_box(a.get("text", ""), a.get("lang"), quotes_by.get(aid, []), modals)

    first, rest = ids[:3], ids[3:]
    if first:
        cols = st.columns(len(first))
        for col, aid in zip(cols, first):
            with col:
                article_col(aid)
    if rest:
        with st.expander(f"{len(rest)} more articles"):
            for aid in rest:
                article_col(aid)

    if f.get("type") in DEF_TYPES:
        render_definition_diff(f, quotes_by, ids)

    st.markdown(f"**Recommended action: {rec_label(f.get('recommendation'))}**")
    if f.get("rationale"):
        st.markdown(f.get("rationale"))
    if extra:
        with st.expander("Detector details"):
            st.json(extra)

    # ---- expert review
    st.markdown("---")
    st.markdown("#### Expert review")
    if r.get("decision") and r.get("decision") != "pending":
        st.info(f"Saved: **{LABELS['decisions'].get(r['decision'], r['decision'])}** · "
                f"{rec_label(r.get('final_recommendation'))} · {r.get('reviewer') or 'unknown reviewer'} · "
                f"{r.get('timestamp', '')}")
    dec_opts = ["accepted", "modified", "rejected"]
    with st.form(f"review-{k}"):
        cur = r.get("decision") if r.get("decision") in dec_opts else "accepted"
        decision = st.radio("Decision", dec_opts, index=dec_opts.index(cur),
                            format_func=LABELS["decisions"].get, horizontal=True)
        rec0 = r.get("final_recommendation") or f.get("recommendation")
        final = st.selectbox("Final recommendation", RECS, index=RECS.index(rec0) if rec0 in RECS else 0,
                             format_func=rec_label)
        note = st.text_area("Note", value=r.get("note", ""))
        reviewer = st.text_input("Reviewer", value=r.get("reviewer", "") or st.session_state.get("reviewer", ""))
        if st.form_submit_button("Save review", type="primary"):
            update_review(fid, decision=decision, final_recommendation=final, note=note, reviewer=reviewer,
                          timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"))
            st.session_state["reviewer"] = reviewer
            st.rerun()

    # ---- AI draft
    st.markdown("#### Unified wording")
    has_ai = ai_assist is not None and hasattr(ai_assist, "draft")
    if st.button("Draft unified wording with AI", key=f"draft-{k}", disabled=not has_ai):
        arts = [BY_ID[i] for i in ids if i in BY_ID]
        with st.spinner("Drafting…"):
            try:
                d = ai_assist.draft(f, arts)
            except Exception as e:  # noqa: BLE001
                d = {"mode": "error", "error": str(e), "prompt": ""}
        cur_r = load_reviews().get(fid) or {}
        update_review(fid, ai_draft=d,
                      final_recommendation=cur_r.get("final_recommendation") or f.get("recommendation"))
        st.rerun()
    if not has_ai:
        st.caption("module not available yet (ai_assist.py)")
    if r.get("ai_draft"):
        render_ai_draft(r["ai_draft"])


def finding_card(f, ctx, i):
    """One-line card with an Open button. Returns True when clicked."""
    c1, c2 = st.columns([6, 1])
    with c1:
        st.markdown(f"**{SEV_ICON.get(f.get('severity'), '')} · {html.escape(type_label(f.get('type')))}** — "
                    f"{html.escape(f.get('summary') or f['id'])}  \n"
                    f"<small>{html.escape(', '.join(disp(a) for a in f.get('article_ids', [])))}</small>",
                    unsafe_allow_html=True)
    with c2:
        return st.button("Open", key=f"open-{ctx}-{i}-{f['id']}")


def card_list(items, ctx):
    key = f"sel-{ctx}"
    for i, f in enumerate(items):
        if finding_card(f, ctx, i):
            st.session_state[key] = f["id"]
    fid = st.session_state.get(key)
    if fid and fid in F_BY_ID:
        st.markdown("---")
        if st.button("Close", key=f"close-{ctx}"):
            st.session_state.pop(key, None)
            st.rerun()
        render_finding(F_BY_ID[fid], ctx)


# ---------------------------------------------------------------- tab: overview
with tab_o:
    try:
        metrics_row()
        cov = coverage if isinstance(coverage, list) else []
        cov = [c for c in cov if isinstance(c, dict) and c.get("articles_a")]
        if cov:
            best = max(cov, key=lambda c: float(c.get("share_of_a_with_a_match") or 0))
            n_a = int(best.get("articles_a") or 0)
            x = round(float(best.get("share_of_a_with_a_match") or 0) * n_a)
            st.metric(f"{best.get('reg_a')} sections with a near-copy in {best.get('reg_b')}", f"{x:,} of {n_a:,}",
                      f"{float(best.get('share_of_a_with_a_match') or 0):.0%}", delta_color="off")
            with st.expander("Coverage per regulation pair"):
                stretch(st.dataframe, pd.DataFrame(cov), hide_index=True)
        ov = overview_matrix()
        if ov is None:
            st.info("No findings yet. Run the analysis (sidebar) or switch on demo data.")
        else:
            st.markdown("**Findings by type and regulation pair**")
            try:
                styled = ov.style.background_gradient(cmap="Reds", axis=None)
                stretch(st.dataframe, styled)
            except Exception:  # noqa: BLE001  (matplotlib missing)
                stretch(st.dataframe, ov)
        top = sorted([f for f in findings if f.get("severity") == "high"],
                     key=lambda f: (-float(f.get("confidence") or 0), f["id"]))[:5]
        if top:
            st.markdown("**Top high-severity findings**")
            card_list(top, "ov")
    except Exception as e:  # noqa: BLE001
        st.error(str(e))


# ---------------------------------------------------------------- tab: findings
with tab_f:
    try:
        if not findings:
            st.info("No findings yet. Run the analysis (sidebar) or switch on demo data.")
        elif not shown:
            st.info("No findings match the filters.")
        else:
            n_pages = max(1, (len(shown) + PAGE_SIZE - 1) // PAGE_SIZE)
            st.session_state.setdefault("page", 1)
            if st.session_state["page"] > n_pages:  # filters changed: stay inside the range
                st.session_state["page"] = n_pages
            c1, c2 = st.columns([1, 4])
            with c1:
                page = st.number_input("Page", min_value=1, max_value=n_pages, step=1, key="page") \
                    if n_pages > 1 else 1
            start = (int(page) - 1) * PAGE_SIZE
            page_items = shown[start:start + PAGE_SIZE]
            with c2:
                st.caption(f"{len(shown):,} of {len(findings):,} findings match the filters · "
                           f"showing {start + 1}–{start + len(page_items)} (page {int(page)} of {n_pages}) · "
                           "click a row to open it")
            rows = [{
                "ID": short_id(f["id"]),
                "Severity": SEV_ICON.get(f.get("severity"), f.get("severity", "")),
                "Type": type_label(f.get("type")),
                "Articles": ", ".join(disp(a) for a in f.get("article_ids", [])),
                "Summary": f.get("summary", ""),
                "Recommendation": rec_label(f.get("recommendation")),
                "Review": LABELS["decisions"].get(status_of(f["id"]), status_of(f["id"])),
            } for f in page_items]
            df = pd.DataFrame(rows)
            sel_idx = None
            try:
                ev = stretch(st.dataframe, df, hide_index=True, on_select="rerun",
                             selection_mode="single-row", key=f"findings_table_{int(page)}")
                rows_sel = ev.selection.rows if ev is not None and hasattr(ev, "selection") else []
                if rows_sel:
                    sel_idx = rows_sel[0]
            except TypeError:
                stretch(st.dataframe, df, hide_index=True)
            if sel_idx is None:
                sel_idx = st.selectbox(
                    "Open finding", range(len(page_items)),
                    format_func=lambda i: f"{SEV_ICON.get(page_items[i].get('severity'), '')} · "
                                          f"{page_items[i].get('summary', page_items[i]['id'])}")
            st.markdown("---")
            render_finding(page_items[sel_idx], "fd")
    except Exception as e:  # noqa: BLE001
        st.error(str(e))


# ---------------------------------------------------------------- tab: demo
with tab_demo:
    try:
        pins = sorted([(r.get("pinned_at") or "", fid) for fid, r in reviews.items()
                       if isinstance(r, dict) and r.get("pinned") and fid in F_BY_ID])
        if not pins:
            st.info("No pinned findings yet. Open a finding and switch on “Pin for demo”.")
        else:
            st.caption(f"{len(pins)} pinned finding(s), in pin order.")
            card_list([F_BY_ID[fid] for _, fid in pins], "demo")
    except Exception as e:  # noqa: BLE001
        st.error(str(e))


# ---------------------------------------------------------------- tab: impact
with tab_i:
    try:
        if not articles:
            st.info("No articles loaded.")
        else:
            ids_sorted = sorted(a["id"] for a in articles if isinstance(a, dict) and a.get("id"))
            aid = st.selectbox("Article", ids_sorted, format_func=disp_title)
            inv = [f for f in findings if aid in f.get("article_ids", [])]
            refs_in = [r for r in (references or []) if isinstance(r, dict) and r.get("resolved_id") == aid]
            sims = []
            for p in similarity or []:
                try:
                    a_, b_, s_ = p[0], p[1], float(p[2])
                except Exception:  # noqa: BLE001
                    continue
                if s_ >= 0.4 and aid in (a_, b_):
                    sims.append((b_ if a_ == aid else a_, s_))
            sims.sort(key=lambda x: -x[1])
            n = len(inv) + len(refs_in) + len(sims)
            st.markdown(f"### Changing this article affects {n} place{'s' if n != 1 else ''}")
            c1, c2, c3 = st.columns(3)
            with c1:
                st.markdown(f"**Findings involving it ({len(inv)})**")
                for f in inv[:100]:
                    others = [disp(x) for x in f.get("article_ids", []) if x != aid]
                    st.markdown(f"- {SEV_ICON.get(f.get('severity'), '')} {type_label(f.get('type'))}: "
                                f"{f.get('summary', '')}" + (f" — with {', '.join(others)}" if others else ""))
                if not inv:
                    st.caption("None")
            with c2:
                st.markdown(f"**Referenced from ({len(refs_in)})**")
                for r in refs_in[:100]:
                    st.markdown(f"- {disp_title(r.get('from'), True)}")
                if not refs_in:
                    st.caption("None" if references else "references.json not available")
            with c3:
                st.markdown(f"**Similar articles ({len(sims)})**")
                for oid, s in sims[:100]:
                    st.markdown(f"- {disp_title(oid, True)} · score {s:.2f}")
                if not sims:
                    st.caption("None" if similarity else "similarity.json not available")
            a = BY_ID.get(aid)
            if a:
                with st.expander("Article text (read-only)"):
                    text_box(a.get("text", ""), a.get("lang"))
    except Exception as e:  # noqa: BLE001
        st.error(str(e))


# ---------------------------------------------------------------- tab: terms
with tab_t:
    try:
        tdf = terms_df()
        if tdf is None:
            st.info("terms.json not available yet. Run the analysis.")
        else:
            st.caption("Highlighted: defined more than once, or not in CAR-DEF.")
            only_issues = st.toggle("Only highlighted terms", value=len(tdf) > 500)
            view = tdf[(tdf["count"] > 1) | (tdf["in CAR-DEF"] == "no")] if only_issues else tdf

            def _hl(row):
                bad = row["count"] > 1 or row["in CAR-DEF"] == "no"
                return ["background-color: rgba(255,200,0,.25)" if bad else ""] * len(row)

            if len(view) <= 2000:
                stretch(st.dataframe, view.style.apply(_hl, axis=1), hide_index=True)
            else:
                stretch(st.dataframe, view, hide_index=True)
    except Exception as e:  # noqa: BLE001
        st.error(str(e))


# ---------------------------------------------------------------- tab: draft check
with tab_d:
    try:
        st.markdown('<div class="rl-h">Check a new draft</div><div class="rl-sub">Paste proposed text to see '
                    'where it may repeat an existing rule. This is an early review lead, not a legal clearance.'
                    '</div>', unsafe_allow_html=True)
        examples = {
            "Try: a new 'apron' definition": "‘apron’ means a defined area of an aerodrome intended to "
            "accommodate aircraft for purposes of loading or unloading passengers, baggage, mail or cargo, "
            "fuelling, parking or maintenance;",
            "Try: a works-safety rule": "The aerodrome operator shall ensure that an airfield work "
            "permit system is established and implemented for all works on the movement area.",
        }
        left, right = st.columns([5, 7], gap="large")
        with left:
            ex_cols = st.columns(len(examples))
            for col, (label, text) in zip(ex_cols, examples.items()):
                if col.button(label, key=f"draft-example-{label}"):
                    st.session_state["draft-text"] = text
            draft_text = st.text_area("Paste a new draft article", height=220, key="draft-text",
                                      placeholder="Paste the article text as it would be issued.")
            if st.button("Check draft", disabled=not draft_text.strip(), type="primary"):
                with st.spinner("Checking the loaded regulations…"):
                    st.session_state["draft_hits"] = draft_matches(draft_text)
                    st.session_state["draft_checked_text"] = draft_text
            st.caption("The draft is only compared, never stored or added to the regulations.")
        with right:
            if st.session_state.get("draft_checked_text") == draft_text and draft_text.strip():
                hits = st.session_state.get("draft_hits") or []
                if not hits:
                    st.info("No likely repetition found in the loaded regulations. An expert review is still needed.")
                else:
                    st.markdown(f'<div class="rl-h">{len(hits)} existing article{"s" if len(hits) != 1 else ""} '
                                f'{"say" if len(hits) != 1 else "says"} something similar</div>'
                                f'<div class="rl-sub">Highlighted: wording the draft '
                                f'shares with the existing text. Refer to it instead of repeating it.</div>',
                                unsafe_allow_html=True)
                for i, (article, score) in enumerate(hits):
                    with st.container(border=True, key=f"draft-hit-{i}"):
                        st.warning(f"Possible repetition with **{disp(article['id'], True)}**. Suggested action: "
                                   + ("cross-reference CAR-DEF." if article.get("regulation") == "CAR-DEF"
                                      else "refer to this article or align the wording."))
                        text_box(article.get("text", ""), article.get("lang"),
                                 shared_phrases(draft_text, article.get("text", "")))
                        st.caption(f"{'Close' if score >= 0.4 else 'Possible'} match. "
                                   "A lead for review, not a legal conclusion.")
                        with st.expander("Technical match details"):
                            st.caption(f"Text similarity: {score:.2f}")
            else:
                st.markdown('<div class="rl-sub" style="margin-top:8px">Matches appear here: the existing articles '
                            'that already say what the draft says, with the shared wording highlighted.</div>',
                            unsafe_allow_html=True)
    except Exception as e:  # noqa: BLE001
        st.error(str(e))


# ---------------------------------------------------------------- tab: evaluation
with tab_e:
    try:
        if not evaluation:
            st.markdown('<div class="rl-h">Expert benchmark</div><div class="rl-sub">No independent '
                        'expert-labelled case set has been supplied, so recall and expert acceptance cannot '
                        'be reported yet.</div>', unsafe_allow_html=True)
            st.info("evaluation.json is generated by evaluate.py when data/expert_labels.csv is available. "
                    "The 20-case assistant assessment in scorecard.json is separate from this expert benchmark.")
        else:
            n, k = evaluation.get("labels", 0), evaluation.get("found", 0)
            c1, c2 = st.columns(2)
            c1.metric("Expert-labeled cases found", f"{k} of {n}",
                      f"recall {float(evaluation.get('recall') or 0):.0%}", delta_color="off")
            acc = evaluation.get("expert_acceptance_rate")
            c2.metric("Expert acceptance rate", "—" if acc is None else f"{float(acc):.0%}")
            pt = evaluation.get("per_type") or {}
            if pt:
                st.markdown("**Per type**")
                rows = []
                for t, v in pt.items():
                    row = {"type": type_label(t)}
                    row.update(v if isinstance(v, dict) else {"value": v})
                    rows.append(row)
                stretch(st.dataframe, pd.DataFrame(rows), hide_index=True)
            missed = evaluation.get("missed") or []
            if missed:
                st.markdown(f"**Missed ({len(missed)})**")
                stretch(st.dataframe, pd.DataFrame(missed), hide_index=True)
    except Exception as e:  # noqa: BLE001
        st.error(str(e))
