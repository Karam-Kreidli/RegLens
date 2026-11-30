"""RegLens look and feel: airfield signage for the headline, flight-progress strips for cases.

Design language (kept small on purpose):
- Sign array (header only): black panel with yellow legend = location sign (the product name);
  yellow panel with black legend + arrow = direction sign (repetition: point to the single source);
  red panel with white legend = mandatory instruction sign, used only for shall/should contradictions.
- Strips: each case is a flight-progress strip with a lane band; the recommended action is a small
  direction sign. Everything else stays quiet: apron grey, white panels, chart-blue for data.
All helpers return HTML strings or Altair charts; app.py decides where they go.
"""
from __future__ import annotations

import html
import re
from collections import Counter

INK = "#1E2328"
INK_2 = "#5A626B"
APRON = "#EEF0EE"
LINE = "#D3D7D3"
SIGN_BLACK = "#000000"
SIGN_YELLOW = "#FFC72C"
MANDATORY_RED = "#C4122F"
CHART_BLUE = "#1C4E9C"

# Lane identity: band colour + plain name. Validated as a categorical set (dataviz validator, light);
# the yellow sits below 3:1 on white, so every band is always shown with its text label.
LANES = {
    "definitions": ("#1C4E9C", "Definition"),
    "requirements": ("#00957F", "Requirement"),
    "obligations": ("#C4122F", "Shall / should"),
    "references": ("#E0A800", "Reference"),
    "other": ("#8A9099", "Not checked"),
}
# Recommended action → (arrow on the direction sign, words). Arrows follow the action's meaning.
ACTIONS = {
    "cross_reference": ("←", "Cross-reference"),
    "move_to_common": ("↑", "Move to common regulation"),
    "harmonize_wording": ("⇄", "Harmonize wording"),
    "keep_with_justification": ("■", "Keep with justification"),
    "correct_reference": ("↻", "Correct reference"),
}
STATUS = {  # reserved status colours, always with a word
    "to review": ("#B9BFC4", "To review"),
    "accepted": ("#2E7D4F", "Accepted"),
    "modified": ("#1C4E9C", "Modified"),
    "rejected": ("#C4122F", "Rejected"),
}
REG_ORDER = ["CAR-DEF", "CAR-BR", "Part-ADR", "Part-ACM", "Part-TRG", "Part-VFI"]


def e(s) -> str:
    return html.escape(str(s if s is not None else ""))


def short_reg(reg: str) -> str:
    m = re.match(r"CAR-AGA-PART-(\w+)$", reg or "")
    return f"Part-{m.group(1)}" if m else (reg or "")


def place_code(article_id: str) -> str:
    reg, _, no = (article_id or "").partition("|")
    if reg == "CAR-DEF":
        return f"CAR-DEF ‘{no}’"
    if re.fullmatch(r"\d+[A-Za-z]?", no or ""):
        return f"{short_reg(reg)} Art. {no}"
    return f"{short_reg(reg)} {no}".strip()


CSS = f"""
<style>
:root {{ --ink:{INK}; --ink-2:{INK_2}; --line:#E2E6EB; --night:#0E2240; --night-2:#16305A;
        --amber:#FFC72C; --amber-soft:#FFF3CC; --red:{MANDATORY_RED}; --red-soft:#FCE3E7;
        --chart:{CHART_BLUE}; --chart-soft:#E6EEFA; --card:#FFFFFF; }}
.block-container {{ padding-top: 1.4rem; max-width: 1280px; }}
header[data-testid="stHeader"] {{ background: transparent; }}

/* ---------- hero: one rounded night-apron panel ---------- */
.rl-hero {{ position:relative; overflow:hidden; border-radius:28px; padding:34px 40px 46px; margin-bottom:18px;
           background: radial-gradient(120% 140% at 85% -20%, #24477F 0%, var(--night) 55%);
           color:#E9EEF6; }}
.rl-hero .brand {{ display:flex; align-items:center; gap:10px; font-weight:800; font-size:17px; color:#FFFFFF;
                  margin-bottom:18px; }}
.rl-hero .brand i {{ width:10px; height:10px; border-radius:50%; background:var(--amber);
                    box-shadow:0 0 0 4px rgba(255,199,44,.18); }}
.rl-hero .brand span {{ font-weight:400; color:#A9B8D0; }}
.rl-hero h1 {{ font-size:34px; line-height:1.32; font-weight:600; letter-spacing:-0.4px; margin:0; padding:0;
              color:#FFFFFF; max-width:36ch; }}
.rl-hero.compact {{ display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:12px;
                   padding:16px 24px 22px; border-radius:22px; }}
.rl-hero.compact .brand {{ margin:0; }}
.rl-hero.compact .chips {{ display:flex; flex-wrap:wrap; gap:8px; }}
.rl-hero.compact .pill {{ padding:4px 12px 3px; border-radius:999px; font-weight:700; font-size:13.5px; }}
.rl-hero.compact .rl-lights {{ bottom:6px; left:24px; right:24px; }}
.rl-hero .pill.rep {{ background:var(--amber); color:#1B1B1B; }}
.rl-hero .pill.con {{ background:#E8445A; color:#FFFFFF; }}
.rl-hero .pill.old {{ background:rgba(255,255,255,.14); color:#FFFFFF; }}
[data-testid="stHeaderActionElements"] {{ display:none !important; }}
.rl-hero h1 .pill {{ display:inline-flex; align-items:baseline; gap:6px; padding:0 14px 0; margin:3px 2px;
                    border-radius:999px; font-weight:800; white-space:nowrap; line-height:1.45; }}
.rl-hero h1 .pill.rep {{ background:var(--amber); color:#1B1B1B; }}
.rl-hero h1 .pill.con {{ background:#E8445A; color:#FFFFFF; }}
.rl-hero h1 .pill.old {{ background:rgba(255,255,255,.14); color:#FFFFFF; }}
.rl-hero p {{ margin:18px 0 0; max-width:70ch; color:#B9C6DA; font-size:15.5px; line-height:1.55; }}
.rl-lights {{ position:absolute; left:40px; right:40px; bottom:18px; height:8px;
             background: radial-gradient(circle, #5FA8FF 0 2.5px, transparent 3px) 0 50%/34px 8px repeat-x;
             opacity:.55; }}
.rl-lights::after {{ content:""; position:absolute; left:0; right:0; top:50%; height:1px;
                    background: linear-gradient(90deg, transparent, rgba(255,255,255,.08), transparent); }}

/* ---------- headings ---------- */
.rl-h {{ font-size:19px; font-weight:800; margin: 2px 0 4px; color:var(--ink); letter-spacing:-0.2px; }}
.rl-sub {{ font-size:14.5px; color:var(--ink-2); margin:0 0 12px; line-height:1.5; max-width:72ch; }}

/* ---------- rounded surfaces ---------- */
div[data-testid="stVerticalBlockBorderWrapper"] {{ border-radius:20px !important; }}
.st-key-ai-panel, .st-key-decision-panel, .st-key-overview-progress, .st-key-overview-matrix,
.st-key-overview-trust, .st-key-structure-ledger, div[class*="st-key-place-"], div[class*="st-key-draft-hit-"] {{
    background:var(--card); border-radius:20px !important; border-color:var(--line) !important; }}
.st-key-ai-panel {{ background: linear-gradient(180deg, var(--chart-soft) 0, #FFFFFF 120px) !important; }}
.st-key-decision-panel [data-testid="stForm"] {{ border:none; padding:0; }}
[data-testid="stAlert"] {{ border-radius:14px; }}
.stButton button, .stDownloadButton button, [data-testid="stFormSubmitButton"] button {{ border-radius:999px !important;
    padding-left:18px; padding-right:18px; font-weight:600; }}

/* tabs as soft pills */
div[role="tablist"] {{ gap:4px; background:#E4E8EE; padding:5px; border-radius:999px; width:fit-content;
                      max-width:100%; border:none !important; }}
[data-testid="stTab"] {{ border-radius:999px !important; padding:6px 16px !important; height:auto !important;
                         margin:0 !important; }}
[data-testid="stTab"][aria-selected="true"] {{ background:#FFFFFF !important; box-shadow:0 1px 3px rgba(14,34,64,.14); }}
[data-testid="stTab"][aria-selected="true"] p {{ color:var(--ink) !important; }}
[data-testid="stTab"] p {{ font-weight:600 !important; }}
.react-aria-SelectionIndicator {{ display:none !important; }}

/* ---------- case cards ---------- */
.rl-strip {{ display:grid; grid-template-columns: minmax(0,3.3fr) minmax(0,2.2fr) minmax(200px,1.2fr) 110px;
            align-items:center; gap:18px; background:var(--card); border:1px solid var(--line);
            border-radius:18px; padding:14px 18px; margin:3px 0; }}
.rl-strip > div {{ min-width:0; }}
.rl-strip .lane {{ display:inline-flex; align-items:center; gap:7px; font-size:12.5px; font-weight:600;
                  color:var(--ink-2); margin-bottom:5px; }}
.rl-strip .lane i {{ width:9px; height:9px; border-radius:50%; display:inline-block; }}
.rl-strip .t {{ font-weight:600; font-size:15.5px; line-height:1.35; color:var(--ink);
               overflow:hidden; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; }}
.rl-strip .s {{ font-size:13px; color:var(--ink-2); margin-top:3px; }}
.rl-strip .codes {{ font-size:13px; color:var(--ink-2); line-height:1.55; }}
.rl-strip .codes span {{ display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.rl-strip.is-open {{ border-color: var(--chart); box-shadow: 0 0 0 2px var(--chart-soft); }}
.rl-act {{ white-space:nowrap; display:inline-flex; align-items:center; gap:8px; background:var(--amber-soft);
          color:#5A4300; font-weight:600; font-size:13.5px; padding:6px 13px; border-radius:999px; }}
.rl-act b {{ font-size:15px; line-height:1; color:#8A6500; }}
.rl-act.mand {{ background:var(--red-soft); color:#7A0A1C; }}
.rl-status {{ display:inline-flex; align-items:center; gap:8px; font-size:13.5px; color:var(--ink); }}
.rl-status i {{ width:9px; height:9px; border-radius:50%; display:inline-block; }}
div[class*="st-key-open-case-"] button, div[class*="st-key-start-case-"] button {{ width:100%; }}

/* ---------- case header ---------- */
.rl-card-head {{ background:var(--card); border:1px solid var(--line); border-radius:24px; padding:24px 28px 22px;
                margin: 6px 0 16px; }}
.rl-card-head .lane {{ display:inline-flex; align-items:center; gap:8px; font-size:13.5px; font-weight:600;
                      color:var(--ink-2); }}
.rl-card-head .lane i {{ width:10px; height:10px; border-radius:50%; }}
.rl-card-head h2 {{ font-size:26px; font-weight:800; line-height:1.25; margin:8px 0 14px; padding:0; color:var(--ink);
                   letter-spacing:-0.3px; }}
.rl-card-head .rec {{ display:flex; gap:12px; align-items:center; flex-wrap:wrap; margin-bottom:14px; }}
.rl-card-head .why {{ font-size:16px; line-height:1.6; max-width:85ch; color:var(--ink); }}
.rl-card-head .home {{ font-size:14px; color:var(--ink-2); background:#F2F4F7; padding:6px 13px; border-radius:999px; }}
.rl-card-head .home b {{ color:var(--ink); font-weight:600; }}
.rl-compare {{ display:flex; gap:12px; flex-wrap:wrap; align-items:center; margin:6px 0 12px; }}
.rl-compare .who {{ font-size:13px; color:var(--ink-2); margin-right:6px; }}
.rl-compare > div {{ display:flex; align-items:center; }}

/* ---------- progress + ledger ---------- */
.rl-bar {{ display:flex; gap:3px; height:12px; margin:12px 0 10px; }}
.rl-bar span {{ display:block; height:100%; border-radius:999px; min-width:6px; }}
.rl-legend {{ display:flex; flex-wrap:wrap; gap:6px 16px; font-size:13.5px; color:var(--ink); }}
.rl-legend i {{ width:9px; height:9px; border-radius:50%; display:inline-block; margin-right:6px; }}
.rl-big {{ font-size:40px; font-weight:800; line-height:1; color:var(--ink); font-variant-numeric:tabular-nums;
          letter-spacing:-0.5px; }}
.rl-big small {{ font-size:15px; font-weight:400; color:var(--ink-2); margin-left:8px; letter-spacing:0; }}
.rl-ledger > div {{ display:grid; grid-template-columns: 104px 1fr; align-items:center; gap:14px; padding:8px 0; }}
.rl-ledger .v {{ font-size:22px; font-weight:800; font-variant-numeric:tabular-nums; color:var(--chart);
                 background:var(--chart-soft); border-radius:14px; padding:8px 0 6px; text-align:center; }}
.rl-ledger .l {{ font-size:14.5px; color:var(--ink); line-height:1.4; }}
.rl-paper {{ background:#FFFFFF; border:1px solid var(--line); border-radius:20px; padding:36px 48px;
             max-width:760px; margin-top:8px; }}
.rl-paper h3 {{ font-size:22px; font-weight:800; margin:0 0 14px; padding:0; }}
.rl-paper p {{ font-size:14.5px; line-height:1.6; margin:0 0 10px; white-space:pre-wrap; max-width:72ch; }}

mark {{ background:#FFE38F; color:inherit; padding:1px 3px; border-radius:5px; }}
.rl-text {{ background:#F8F9FB !important; border:none !important; border-radius:14px !important; }}

@media (max-width: 900px) {{
  .rl-hero {{ padding:26px 22px 40px; border-radius:22px; }}
  .rl-hero h1 {{ font-size:25px; }}
  .rl-strip {{ grid-template-columns: 1fr; gap:10px; }}
}}
@media (prefers-reduced-motion: no-preference) {{
  .rl-lights {{ animation: rl-run 6s linear infinite; }}
  @keyframes rl-run {{ from {{ background-position: 0 50%; }} to {{ background-position: 34px 50%; }} }}
}}
</style>
"""


def sign_array(lane_counts: Counter, n_articles: int, n_docs: int, compact: bool = False) -> str:
    """The header: one sentence that carries the counts, on a night-apron panel with taxiway edge lights.
    compact: a slim bar for working tabs, so the case stays near the top of the screen."""
    d, r = lane_counts.get("definitions", 0), lane_counts.get("requirements", 0)
    o, ref = lane_counts.get("obligations", 0), lane_counts.get("references", 0)
    if compact:
        return ('<div class="rl-hero compact"><div class="brand"><i></i>RegLens <span>for GCAA regulation review'
                '</span></div><div class="chips">'
                f'<span class="pill rep">{d:,} definitions</span><span class="pill rep">{r:,} requirements</span>'
                f'<span class="pill con">{o:,} shall / should</span><span class="pill old">{ref:,} old references'
                '</span></div><div class="rl-lights" aria-hidden="true"></div></div>')
    return (
        '<div class="rl-hero">'
        '<div class="brand"><i></i>RegLens <span>for GCAA regulation review</span></div>'
        f'<h1>In {n_docs} regulations, <span class="pill rep">{d:,} definitions</span> repeat CAR-DEF, '
        f'<span class="pill rep">{r:,} requirements</span> appear more than once, and '
        f'<span class="pill con">{o:,} rules</span> say ‘shall’ in one Part and ‘should’ in another.</h1>'
        f'<p>RegLens read {n_articles:,} articles and recommends one fix per case, citing the regulation and '
        f'article. Every quote is matched word for word against its PDF; {ref} outdated references are flagged too. '
        'The expert decides. Official text is never changed.</p>'
        '<div class="rl-lights" aria-hidden="true"></div>'
        '</div>'
    )


def action_sign(action: str, mandatory: bool = False) -> str:
    arrow, words = ACTIONS.get(action, ("", action or ""))
    return (f'<span class="rl-act{" mand" if mandatory else ""}"><b aria-hidden="true">{arrow}</b>'
            f'{e(words)}</span>')


def status_dot(status: str) -> str:
    color, words = STATUS.get(status, ("#B9BFC4", status))
    return f'<span class="rl-status"><i style="background:{color}"></i>{e(words)}</span>'


def strip(case: dict, status: str, is_open: bool = False) -> str:
    color, lane_name = LANES.get(case.get("lane"), LANES["other"])
    places = case.get("places") or []
    codes = "".join(f"<span>{e(place_code(p.get('article_id')))}</span>" for p in places[:3])
    if len(places) > 3:
        codes += f"<span>and {len(places) - 3} more</span>"
    return (
        f'<div class="rl-strip{" is-open" if is_open else ""}">'
        f'<div><div class="lane"><i style="background:{color}"></i>{e(lane_name)}</div>'
        f'<div class="t">{e(case.get("title") or case.get("id"))}</div>'
        f'<div class="s">{e(case.get("label", ""))}</div></div>'
        f'<div class="codes">{codes}</div>'
        f'<div>{action_sign(case.get("action"), case.get("lane") == "obligations")}</div>'
        f'<div>{status_dot(status)}</div>'
        '</div>'
    )


def card_head(case: dict, home_label: str) -> str:
    color, lane_name = LANES.get(case.get("lane"), LANES["other"])
    n = len(case.get("places") or [])
    return (
        f'<div class="rl-card-head"><div class="lane"><i style="background:{color}"></i>{e(lane_name)}: '
        f'{e(case.get("label", ""))}, in {n} place{"s" if n != 1 else ""}</div>'
        f'<h2>{e(case.get("title") or case.get("id"))}</h2>'
        f'<div class="rec">{action_sign(case.get("action"), case.get("lane") == "obligations")}'
        f'<span class="home">Single source <b>{e(home_label)}</b></span></div>'
        f'<div class="why">{e(case.get("reason") or "")}</div>'
        '</div>'
    )


def compare_signs(tool_action: str, ai_action: str) -> str:
    return ('<div class="rl-compare"><div><span class="who">RegLens</span>' + action_sign(tool_action)
            + '</div><div><span class="who">AI</span>' + action_sign(ai_action) + '</div></div>')


def tidy_ids(text: str, known_ids=None) -> str:
    """Model text cites raw ids like 'CAR-AGA-PART-ADR|CS ADR-DSN.M.750'; show them the way people say them.
    With known_ids, the longest real article id at each spot is replaced by its plain code."""
    text = str(text or "")
    if known_ids:
        by_reg = {}
        for k in known_ids:
            reg = k.split("|", 1)[0]
            by_reg.setdefault(reg, []).append(k)
        for v in by_reg.values():
            v.sort(key=len, reverse=True)
        out, i = [], 0
        for m in re.finditer(r"\b(CAR-[A-Z]+(?:-PART-[A-Z]+)?)\|", text):
            if m.start() < i:
                continue
            hit = next((k for k in by_reg.get(m.group(1), []) if text.startswith(k, m.start())), None)
            if hit:
                out.append(text[i:m.start()] + place_code(hit))
                i = m.start() + len(hit)
        text = "".join(out) + text[i:]
    return re.sub(r"\b(CAR-[A-Z]+(?:-PART-[A-Z]+)?)\|", lambda m: f"{short_reg(m.group(1))} ", text)


def progress(status_counts: Counter, total: int) -> str:
    decided = total - status_counts.get("to review", 0)
    order = ["accepted", "modified", "rejected", "to review"]
    bar = "".join(
        f'<span style="flex:{status_counts.get(s, 0)};background:{STATUS[s][0]}" '
        f'title="{STATUS[s][1]}: {status_counts.get(s, 0)}"></span>'
        for s in order if status_counts.get(s, 0))
    legend = "".join(f'<span><i style="background:{STATUS[s][0]}"></i>{STATUS[s][1]} {status_counts.get(s, 0):,}</span>'
                     for s in order)
    return (f'<div class="rl-big">{decided:,}<small>of {total:,} cases decided by the expert</small></div>'
            f'<div class="rl-bar" role="img" aria-label="{decided} of {total} decided">{bar}</div>'
            f'<div class="rl-legend">{legend}</div>')


def ledger(items: list[tuple[str, str]]) -> str:
    return '<div class="rl-ledger">' + "".join(
        f'<div><div class="v">{e(v)}</div><div class="l">{e(label)}</div></div>' for v, label in items) + '</div>'


def pair_matrix(cases: list[dict]):
    """Altair heatmap: how many cases link each pair of documents (lower triangle, diagonal = within one)."""
    import altair as alt
    import pandas as pd

    counts = Counter()
    for c in cases:
        if c.get("lane") == "other":
            continue
        regs = sorted({short_reg((p.get("article_id") or "").split("|", 1)[0]) for p in c.get("places") or []},
                      key=lambda r: REG_ORDER.index(r) if r in REG_ORDER else 99)
        if len(regs) == 1:
            counts[(regs[0], regs[0])] += 1
        for i in range(len(regs)):
            for j in range(i + 1, len(regs)):
                counts[(regs[j], regs[i])] += 1
    present = [r for r in REG_ORDER if any(r in k for k in counts)]
    rows = []
    for i, a in enumerate(present):
        for j, b in enumerate(present):
            if j > i:
                continue
            n = counts.get((a, b), 0)
            what = "within the same document" if a == b else f"between {b} and {a}"
            rows.append({"row": a, "col": b, "cases": n,
                         "tip": f"{n} case{'s' if n != 1 else ''} {what}"})
    df = pd.DataFrame(rows)
    vmax = max(1, int(df["cases"].max())) if len(df) else 1
    base = alt.Chart(df).encode(
        x=alt.X("col:N", sort=present, title=None, axis=alt.Axis(orient="top", labelAngle=0, labelPadding=8)),
        y=alt.Y("row:N", sort=present, title=None, axis=alt.Axis(labelPadding=8)),
        tooltip=[alt.Tooltip("tip:N", title="Repeated or conflicting")],
    )
    cells = base.mark_rect(cornerRadius=10, stroke="#FFFFFF", strokeWidth=4).encode(
        color=alt.condition(
            alt.datum.cases > 0,
            alt.Color("cases:Q", scale=alt.Scale(range=["#CCE0F7", "#0E3D7E"], domain=[1, vmax], type="sqrt"),
                      legend=None),
            alt.value("#F2F4F7")),
    )
    labels = base.mark_text(fontSize=15, fontWeight=700, font="Overpass").encode(
        text=alt.condition(alt.datum.cases > 0, alt.Text("cases:Q"), alt.value("")),
        color=alt.condition(alt.datum.cases > vmax * 0.35, alt.value("#FFFFFF"), alt.value(INK)),
    )
    return (cells + labels).properties(height=330).configure_view(stroke=None).configure_axis(
        domain=False, ticks=False, labelFont="Overpass", labelFontSize=13, labelColor=INK,
        labelFontWeight=600).configure(background="transparent")
