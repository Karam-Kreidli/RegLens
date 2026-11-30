"""Rebuild the two-page prompt kit guide: python prompts/build_guide.py."""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas


OUT = Path(__file__).resolve().with_name("RegLens_prompt_guide.pdf")
W, H = A4
INK = colors.HexColor("#17212b")
MUTED = colors.HexColor("#526273")
ACCENT = colors.HexColor("#d26c32")


def label(c, text, x, y, size=10, color=INK, font="Helvetica"):
    c.setFont(font, size)
    c.setFillColor(color)
    c.drawString(x, y, text)


def paragraph(c, text, x, y, width=475, size=10, leading=15):
    for line in simpleSplit(text, "Helvetica", size, width):
        label(c, line, x, y, size)
        y -= leading
    return y


def section(c, title, y):
    label(c, title, 50, y, 12, ACCENT, "Helvetica-Bold")
    return y - 22


def footer(c, page):
    c.setStrokeColor(colors.HexColor("#d7dfe5"))
    c.line(50, 47, W - 50, 47)
    label(c, "RegLens | Expert review only | Published CAR text stays unchanged", 50, 32, 8, MUTED)
    label(c, str(page), W - 55, 32, 8, MUTED)


def build():
    c = canvas.Canvas(str(OUT), pagesize=A4)
    c.setTitle("RegLens prompt kit guide")
    c.setAuthor("RegLens")
    label(c, "REGLENS", 50, H - 53, 12, ACCENT, "Helvetica-Bold")
    label(c, "Prompt kit", 50, H - 84, 23, INK, "Helvetica-Bold")
    y = paragraph(c, "Five reusable prompts for finding duplication, overlap and conflict across Civil Aviation Regulations. Copy and paste them into an approved, in-house assistant. AI proposes; the regulatory expert decides.", 50, H - 109, size=11, leading=17) - 25
    y = section(c, "Choose the task", y)
    items = [
        ("recommend.md", "Choose one action and explain it with cited articles."),
        ("unify_wording.md", "Draft common text and references for expert review."),
        ("obligation.md", "Review shall versus should without choosing legal force."),
        ("definition.md", "Compare a local definition with CAR-DEF and its precedence rule."),
        ("draft_check.md", "Check a new article against supplied existing articles."),
    ]
    for name, desc in items:
        label(c, name, 55, y, 10, INK, "Helvetica-Bold")
        y = paragraph(c, desc, 170, y, width=355, size=10) - 12
    y -= 8
    y = section(c, "Copy-paste workflow", y)
    for n, text in enumerate([
        "Open the matching Markdown prompt. Replace the five placeholders: case_title, action, home, reason and places.",
        "For each place, paste the regulation, article or term number, PDF page and complete article text exactly as published.",
        "Run the prompt in the approved assistant. Check its JSON action, proposed text, expert checks and exact citations.",
        "Compare every quote to the source PDF. An expert records accept, modify or reject with the reason in RegLens.",
    ], 1):
        label(c, f"{n}.", 55, y, 10, ACCENT, "Helvetica-Bold")
        y = paragraph(c, text, 75, y, width=450) - 13
    y -= 4
    y = section(c, "Data handling", y)
    paragraph(c, "Published regulation text is public. Unpublished drafts, reviewer notes and API keys belong only in approved systems. Never paste them into an unapproved service. Never treat an AI draft as issued regulation.", 50, y)
    footer(c, 1)
    c.showPage()

    label(c, "REGLENS", 50, H - 53, 12, ACCENT, "Helvetica-Bold")
    label(c, "Review and output rules", 50, H - 84, 23, INK, "Helvetica-Bold")
    y = H - 117
    y = section(c, "What the JSON means", y)
    for title, body in [
        ("action", "A candidate: cross-reference, move to common, harmonize wording, keep with justification, or correct reference."),
        ("justification", "A short reason naming the regulation and article for each important claim."),
        ("proposed_text", "Always marked DRAFT. It may be blank when a substantive conflict needs the expert's choice."),
        ("expert_checks", "Questions the assistant cannot decide, including scope, legal force and intentional exceptions."),
        ("citations", "Each article ID and quote must be an exact substring of the supplied source text."),
    ]:
        label(c, title, 55, y, 10, INK, "Helvetica-Bold")
        y = paragraph(c, body, 160, y, width=365) - 13
    y -= 9
    y = section(c, "Real-data example", y)
    y = paragraph(c, "CAR-BR Art. 3(18) and CAR-DEF term 'Apron (APN)' both define apron, but CAR-BR also lists baggage. A cross-reference or harmonized definition is a review candidate; the expert must confirm whether that difference is intentional. Copy the actual quotes from the source articles, not this summary.", 50, y) - 25
    y = section(c, "Before accepting a proposal", y)
    for text in [
        "Confirm all cited articles exist and every quotation matches the source exactly, including line breaks.",
        "Check whether the provisions have the same actor, object, scope and legal status.",
        "For shall versus should, ask the expert to choose mandatory, advisory or justified difference.",
        "For definitions, apply specific publication, cover regulation, CAR-BR, then CAR-DEF.",
        "Record the reviewer, decision, final action and reason; never edit the source files.",
    ]:
        label(c, "-", 55, y, 10, ACCENT, "Helvetica-Bold")
        y = paragraph(c, text, 68, y, width=455) - 12
    y -= 10
    y = section(c, "Offline mode", y)
    paragraph(c, "Leave REGLENS_LLM_API_KEY empty for manual mode. Run python ai_assist.py --cases data/mock_cases.json --top 1 to print a filled prompt. For live Qwen drafting on the approved vLLM/SGLang server, set REGLENS_LLM_BASE_URL, REGLENS_LLM_API_KEY and REGLENS_LLM_MODEL. RegLens checks citations after a draft is returned.", 50, y)
    footer(c, 2)
    c.save()
    print(OUT)


if __name__ == "__main__":
    build()
