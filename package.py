"""Create review packages from Case, Decision and AiDraft data.

Everything here is a proposal or a decision record. No regulation source file is
opened for writing, and no AI wording is treated as enacted text.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import zipfile

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import ai_assist


ACTIONS = {"cross_reference", "move_to_common", "harmonize_wording",
           "keep_with_justification", "correct_reference"}
DECISIONS = {"accepted", "modified", "rejected"}


def display_article(article_id: str, page: int | None = None) -> str:
    reg, _, no = (article_id or "").partition("|")
    kind = "term" if reg == "CAR-DEF" else "Art."
    return f"{reg} {kind} {no}" + (f" · p. {page}" if page else "")


def case_status(case: dict, decisions: dict) -> str:
    return (decisions.get(case.get("id"), {}) or {}).get("decision", "to review")


def case_regulations(case: dict) -> list[str]:
    return sorted({p.get("article_id", "").split("|", 1)[0]
                   for p in case.get("places", []) if p.get("article_id")})


def effective_action(case: dict, decisions: dict) -> str:
    d = decisions.get(case.get("id"), {}) or {}
    return d.get("final_action") or case.get("action", "")


def effective_home(case: dict, decisions: dict) -> str:
    d = decisions.get(case.get("id"), {}) or {}
    return d.get("final_home") or case.get("home", "")


def single_source_rows(cases: list[dict], decisions: dict) -> list[dict]:
    """One proposed home per case; rejected cases remain visible as rejected."""
    rows = []
    for case in cases:
        places = case.get("places") or []
        home = effective_home(case, decisions)
        rows.append({
            "case_id": case.get("id", ""), "lane": case.get("lane", "other"),
            "term_or_requirement": (case.get("extra") or {}).get("term") or case.get("title", ""),
            "proposed_home": home, "referring_places": "; ".join(
                display_article(p.get("article_id", ""), p.get("page")) for p in places
                if p.get("article_id") != home),
            "all_places": "; ".join(display_article(p.get("article_id", ""), p.get("page")) for p in places),
            "proposed_action": effective_action(case, decisions),
            "decision": case_status(case, decisions),
        })
    return rows


def map_metrics(cases: list[dict], decisions: dict) -> dict[str, int]:
    active = [c for c in cases if case_status(c, decisions) != "rejected"]
    return {
        "new_car_def_terms": sum(c.get("lane") == "definitions" and effective_home(c, decisions) == "CAR-DEF (new term)" for c in active),
        "local_definitions_to_reference": sum(
            c.get("lane") == "definitions" and effective_action(c, decisions) == "cross_reference"
            and p.get("article_id") != effective_home(c, decisions)
            and not p.get("article_id", "").startswith("CAR-DEF|")
            for c in active for p in c.get("places") or []),
        "requirements_kept_once": sum(c.get("lane") == "requirements"
                                      and effective_action(c, decisions) in {"cross_reference", "move_to_common"}
                                      for c in active),
    }


def _checked_places(cases: list[dict], articles: list[dict]) -> None:
    by_id = {a.get("id"): a for a in articles if isinstance(a, dict)}
    for case in cases:
        for place in case.get("places") or []:
            aid, quote = place.get("article_id"), place.get("quote")
            article = by_id.get(aid)
            if not article or not isinstance(quote, str) or not quote or quote not in article.get("text", ""):
                raise ValueError(f"Unverified source quote in {case.get('id')}: {aid}")
            if place.get("page") is not None and article.get("page") is not None and place["page"] != article["page"]:
                raise ValueError(f"PDF page differs from loaded article in {case.get('id')}: {aid}")


def _text_cell(cell, value):
    cell.value = "" if value is None else str(value)
    cell.data_type = "s"  # Preserve exact quotes without evaluating formula-like source text.
    cell.alignment = Alignment(vertical="top", wrap_text=True)


def _sheet(wb, name: str, headers: list[str], rows: list[list]):
    ws = wb.create_sheet(name)
    for col, heading in enumerate(headers, 1):
        cell = ws.cell(1, col)
        _text_cell(cell, heading)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="21405A")
    for row_num, row in enumerate(rows, 2):
        for col, value in enumerate(row, 1):
            _text_cell(ws.cell(row_num, col), value)
        if row_num % 2 == 0:
            for cell in ws[row_num]:
                cell.fill = PatternFill("solid", fgColor="F2F6F8")
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max(len(rows) + 1, 1)}"
    for col, heading in enumerate(headers, 1):
        ws.column_dimensions[get_column_letter(col)].width = min(48, max(16, len(heading) + 4))
    return ws


def build_register(cases: list[dict], decisions: dict, ai_drafts: dict, articles: list[dict], path: str | Path) -> Path:
    _checked_places(cases, articles)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    register = []
    places = []
    for case in cases:
        cid = case.get("id", "")
        d, ai = decisions.get(cid, {}) or {}, ai_drafts.get(cid, {}) or {}
        ai = ai_assist.verify_draft(ai, articles) if ai else {}
        register.append([
            cid, case.get("lane"), case.get("title"),
            "; ".join(display_article(p.get("article_id", ""), p.get("page")) for p in case.get("places") or []),
            case.get("action"), case.get("home"), case.get("reason"),
            ai.get("justification"), "verified" if ai.get("citations_verified") else "not verified",
            d.get("decision", "to review"),
            d.get("final_action"), d.get("final_home"), d.get("final_text"),
            d.get("reviewer"), d.get("timestamp"),
        ])
        for p in case.get("places") or []:
            places.append([cid, case.get("lane"), p.get("article_id"),
                           display_article(p.get("article_id", ""), p.get("page")),
                           p.get("page"), p.get("role"), p.get("quote")])
    summary = []
    for field, values in (("lane", [c.get("lane", "other") for c in cases]),
                          ("action", [effective_action(c, decisions) for c in cases]),
                          ("decision", [case_status(c, decisions) for c in cases])):
        summary.extend([[field, key, count] for key, count in sorted(Counter(values).items())])
    wb = Workbook()
    wb.remove(wb.active)
    _sheet(wb, "Register", ["Case ID", "Lane", "Title", "Places and pages", "Recommended action",
                            "Proposed home", "Reason", "AI justification", "AI citation check", "Expert decision",
                            "Final action", "Final home", "Final text", "Reviewer", "Date"], register)
    _sheet(wb, "Places", ["Case ID", "Lane", "Article ID", "Citation", "PDF page", "Role", "Exact source quote"], places)
    _sheet(wb, "Summary", ["Measure", "Value", "Cases"], summary)
    wb.save(path)
    return path


def _document() -> Document:
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = Inches(.75)
    sec.bottom_margin = Inches(.7)
    sec.left_margin = sec.right_margin = Inches(.85)
    styles = doc.styles
    styles["Normal"].font.name = "Aptos"
    styles["Normal"].font.size = Pt(10)
    styles["Title"].font.name = "Aptos Display"
    styles["Title"].font.size = Pt(22)
    styles["Title"].font.color.rgb = RGBColor(0, 0, 0)
    title_ppr = styles["Title"].element.pPr
    border = title_ppr.find(qn("w:pBdr")) if title_ppr is not None else None
    if border is not None:
        title_ppr.remove(border)
    for name in ("Heading 1", "Heading 2"):
        styles[name].font.color.rgb = RGBColor(0, 0, 0)
    return doc


def _approved_text(case: dict, decision: dict) -> str:
    if decision.get("final_text"):
        return str(decision["final_text"])
    return "No wording approved yet; expert drafting required."


def build_memo(cases: list[dict], decisions: dict, ai_drafts: dict, articles: list[dict], path: str | Path) -> Path:
    _checked_places(cases, articles)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = _document()
    doc.add_paragraph("RegLens regulatory amendment proposal", style="Title")
    doc.add_paragraph("Proposals for expert review only. This document does not amend or replace any official Civil Aviation Regulation.")
    regs = sorted({reg for case in cases for reg in case_regulations(case)})
    accepted = [c for c in cases if case_status(c, decisions) in {"accepted", "modified"}]
    rejected = [c for c in cases if case_status(c, decisions) == "rejected"]
    doc.add_heading("Scope and verification", level=1)
    doc.add_paragraph(f"Analysed regulations: {', '.join(regs) or 'none'}. Cases: {len(cases)}; accepted or modified: {len(accepted)}; rejected: {len(rejected)}.")
    doc.add_paragraph("Each source quotation below was checked as an exact substring of the loaded article, with its recorded PDF page checked where available. The regulatory expert must confirm legal scope, edition and final wording before any formal amendment process.")
    if not accepted:
        doc.add_heading("No approved proposals yet", level=1)
        doc.add_paragraph("Accept or modify a case in the workbench to include it in this section.")
    for case in accepted:
        cid = case["id"]
        d, ai = decisions[cid], ai_drafts.get(cid, {}) or {}
        ai = ai_assist.verify_draft(ai, articles) if ai else {}
        doc.add_heading(case.get("title") or cid, level=1)
        doc.add_paragraph(f"Case {cid}. Decision: {d['decision']}. Final action: {effective_action(case, decisions)}. Proposed home: {effective_home(case, decisions)}.")
        doc.add_paragraph(f"Reviewer: {d.get('reviewer') or 'not recorded'}. Decision date: {d.get('timestamp') or 'not recorded'}.")
        for p in case.get("places") or []:
            doc.add_heading(display_article(p.get("article_id", ""), p.get("page")), level=2)
            doc.add_paragraph(p["quote"])
        doc.add_heading("Proposed wording", level=2)
        wording = _approved_text(case, d)
        if d.get("final_text") and not wording.lstrip().upper().startswith("DRAFT"):
            wording = "DRAFT - " + wording
        doc.add_paragraph(wording)
        if effective_action(case, decisions) == "cross_reference":
            home = effective_home(case, decisions)
            for place in case.get("places") or []:
                article_id = place.get("article_id", "")
                if article_id == home:
                    continue
                if case.get("lane") == "definitions" and home.startswith("CAR-DEF|"):
                    term = home.split("|", 1)[1]
                    term = term.split(" (", 1)[0]
                    proposed = (f'Replace the local definition of "{term}" in '
                                f'{display_article(article_id)} with: "{term}" has the meaning '
                                f'given in CAR-DEF.')
                else:
                    proposed = (f"Replace the repeated requirement in {display_article(article_id)} "
                                f"with a reference to {display_article(home)}. Exact legal wording requires expert review.")
                doc.add_paragraph(f"DRAFT reference wording: {proposed}")
        if ai.get("citations_verified") and ai.get("changes_per_place"):
            doc.add_paragraph("AI suggested changes below are DRAFT proposals and are not part of the approved wording unless the expert includes them in the final text.")
            for change in ai["changes_per_place"]:
                if isinstance(change, dict):
                    doc.add_paragraph(f"AI DRAFT for {display_article(change.get('article_id', ''))}: {change.get('change', '')}")
        if d.get("note"):
            doc.add_paragraph(f"Expert note: {d['note']}")
    if rejected:
        doc.add_heading("Appendix rejected cases", level=1)
        for case in rejected:
            d = decisions[case["id"]]
            doc.add_paragraph(f"{case.get('title') or case['id']} ({case['id']}). Rejected by {d.get('reviewer') or 'not recorded'} on {d.get('timestamp') or 'date not recorded'}. Reason: {d.get('note') or 'not recorded'}.")
    doc.save(path)
    return path


def build_map(cases: list[dict], decisions: dict, articles: list[dict], out_dir: str | Path) -> list[Path]:
    _checked_places(cases, articles)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / "RegLens_single_source_map.csv"
    rows = single_source_rows(cases, decisions)
    with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]) if rows else [
            "case_id", "lane", "term_or_requirement", "proposed_home", "referring_places",
            "all_places", "proposed_action", "decision"])
        writer.writeheader()
        writer.writerows(rows)
    metrics = map_metrics(cases, decisions)
    doc = _document()
    doc.add_paragraph("RegLens proposed regulatory structure", style="Title")
    doc.add_paragraph("A future structure for expert discussion. The map is a proposal, not a statement that any provision has changed.")
    doc.add_heading("Proposed consolidation", level=1)
    doc.add_paragraph(f"CAR-DEF would gain {metrics['new_car_def_terms']} terms. {metrics['local_definitions_to_reference']} local definitions would become references. {metrics['requirements_kept_once']} repeated requirements would be kept in one place.")
    doc.add_paragraph("The accompanying CSV identifies the proposed home and referring articles for every case, including cases still awaiting review. Rejected cases remain marked as rejected and are not counted in the proposed consolidation totals.")
    doc.add_heading("Questions for GCAA", level=1)
    doc.add_paragraph("Confirm the governing CAR IX publication and edition for each shared requirement. Decide whether local definitions deliberately take precedence over CAR-DEF. Resolve shall versus should and any differing deadlines before approving common wording.")
    summary_path = out_dir / "RegLens_structure_summary.docx"
    doc.save(summary_path)
    return [csv_path, summary_path]


def build_package(cases: list[dict], decisions: dict, ai_drafts: dict,
                  articles: list[dict], out_dir: str | Path) -> list[Path]:
    """Contract v3 interface. Return the four component paths, not a ZIP."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    return [
        build_register(cases, decisions, ai_drafts, articles, out_dir / "RegLens_decision_register.xlsx"),
        build_memo(cases, decisions, ai_drafts, articles, out_dir / "RegLens_proposal.docx"),
        *build_map(cases, decisions, articles, out_dir),
    ]


def package_zip(files: list[str | Path]) -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as zf:
        for file in files:
            p = Path(file)
            zf.write(p, arcname=p.name)
    return data.getvalue()


def memo_first_page_png(path: str | Path) -> bytes | None:
    """Render the actual first page when LibreOffice and PyMuPDF are installed.

    The export remains usable without these optional local preview tools.
    """
    office = shutil.which("soffice") or shutil.which("soffice.exe")
    if not office and os.name == "nt":
        candidate = Path(os.environ.get("ProgramFiles", "")) / "LibreOffice/program/soffice.com"
        office = str(candidate) if candidate.is_file() else None
    if not office:
        return None
    try:
        import pymupdf
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            subprocess.run([office, f"-env:UserInstallation={(folder / 'profile').as_uri()}",
                            "--headless", "--convert-to", "pdf", "--outdir", temp, str(Path(path).resolve())],
                           capture_output=True, check=True, timeout=4)
            pdf = folder / (Path(path).stem + ".pdf")
            with pymupdf.open(pdf) as document:
                return document[0].get_pixmap(matrix=pymupdf.Matrix(1.1, 1.1)).tobytes("png")
    except (ImportError, OSError, subprocess.SubprocessError, ValueError):
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Build RegLens expert review outputs")
    parser.add_argument("--cases", default="data/cases.json")
    parser.add_argument("--articles", default="data/articles.json")
    parser.add_argument("--decisions", default="data/decisions.json")
    parser.add_argument("--ai", default="data/ai_cases.json")
    parser.add_argument("--out", default="out/")
    parser.add_argument("--memo", help="write the amendment memo to this .docx path")
    parser.add_argument("--map", help="write map files to this directory")
    args = parser.parse_args()

    def load(path, default):
        p = Path(path)
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else default

    cases = load(args.cases, [])
    if not cases and args.cases == "data/cases.json":
        cases = load("data/mock_cases.json", [])
        print("Using sample cases because data/cases.json is not available.")
    articles = load(args.articles, [])
    decisions, ai = load(args.decisions, {}), load(args.ai, {})
    if args.ai == "data/ai_cases.json" and not ai and args.cases == "data/cases.json" and not Path(args.cases).is_file():
        ai = load("data/mock_ai_cases.json", {})
    if args.memo:
        paths = [build_memo(cases, decisions, ai, articles, args.memo)]
    elif args.map:
        paths = build_map(cases, decisions, articles, args.map)
    else:
        paths = build_package(cases, decisions, ai, articles, args.out)
    for path in paths:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
