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
:root {{ --ink:{INK}; --ink-2:{INK_2}; --apron:{APRON}; --line:{LINE}; --sign-black:{SIGN_BLACK};
        --sign-yellow:{SIGN_YELLOW}; --mandatory:{MANDATORY_RED}; --chart:{CHART_BLUE}; }}
.block-container {{ padding-top: 1.6rem; max-width: 1320px; }}
header[data-testid="stHeader"] {{ background: transparent; }}

/* ---------- sign array (the one loud element) ---------- */
.rl-head {{ display:flex; align-items:flex-end; justify-content:space-between; gap:24px; flex-wrap:wrap;
           margin: 0 0 14px; }}
.rl-head p {{ margin:0; color:var(--ink-2); font-size:15px; max-width:62ch; line-height:1.5; }}
.rl-array {{ display:flex; flex-wrap:wrap; gap:4px; background:var(--sign-black); padding:4px;
            border-radius:6px; }}
.rl-sign {{ flex:1 1 150px; display:flex; flex-direction:column; justify-content:space-between; gap:10px;
           padding:14px 16px 12px; border-radius:3px; min-height:118px; font-weight:800; }}
.rl-sign .n {{ font-size:44px; line-height:1; letter-spacing:-0.5px; font-variant-numeric: tabular-nums;
              display:flex; align-items:center; gap:12px; }}
.rl-sign .arrow {{ font-size:34px; line-height:1; }}
.rl-sign .w {{ font-size:15px; line-height:1.25; font-weight:600; }}
.rl-sign.location {{ flex:0 1 200px; background:var(--sign-black); color:var(--sign-yellow);
                    box-shadow: inset 0 0 0 3px var(--sign-yellow); justify-content:center; }}
.rl-sign.location .brand {{ font-size:38px; letter-spacing:-0.5px; line-height:1; }}
.rl-sign.location .w {{ color:#FFE28A; font-weight:400; }}
.rl-sign.direction {{ background:var(--sign-yellow); color:var(--sign-black); }}
.rl-sign.mandatory {{ background:var(--mandatory); color:#FFFFFF; }}
.rl-sign.quiet {{ background:#1A1A1A; color:#C9CDD1; flex:0 1 150px; }}
.rl-under {{ color:var(--ink-2); font-size:15px; line-height:1.5; margin:14px 2px 6px; max-width:96ch; }}

/* ---------- section headings ---------- */
.rl-h {{ font-size:19px; font-weight:800; margin: 4px 0 2px; color:var(--ink); }}
.rl-sub {{ font-size:14px; color:var(--ink-2); margin:0 0 10px; line-height:1.45; max-width:72ch; }}

/* ---------- flight-progress strips ---------- */
.rl-strip {{ display:grid; grid-template-columns: 8px minmax(0,3.2fr) minmax(0,2.3fr) minmax(210px,1.3fr) 108px;
            background:#FFFFFF; border:1px solid var(--line); border-radius:3px; min-height:62px; }}
.rl-strip > div {{ padding:9px 12px; border-left:1px solid var(--line); display:flex; flex-direction:column;
                  justify-content:center; min-width:0; }}
.rl-strip > .band {{ padding:0; border-left:none; border-radius:2px 0 0 2px; }}
.rl-strip .t {{ font-weight:600; font-size:15px; line-height:1.3; color:var(--ink);
               overflow:hidden; text-overflow:ellipsis; display:-webkit-box; -webkit-line-clamp:2;
               -webkit-box-orient:vertical; }}
.rl-strip .s {{ font-size:13px; color:var(--ink-2); margin-top:3px; }}
.rl-strip .codes {{ font-size:13px; color:var(--ink); line-height:1.45; }}
.rl-strip .codes span {{ display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.rl-strip .lane {{ font-size:12px; font-weight:600; color:var(--ink-2); margin-bottom:4px; }}
.rl-strip.is-open {{ border-color: var(--ink); box-shadow: inset 0 0 0 1px var(--ink); }}
.rl-act {{ white-space:nowrap; display:inline-flex; align-items:center; gap:8px; align-self:flex-start; background:var(--sign-yellow);
          color:#000; font-weight:800; font-size:13px; padding:4px 9px 3px; border-radius:2px;
          box-shadow: 0 0 0 2px #000; margin-left:2px; }}
.rl-act b {{ font-size:16px; line-height:1; }}
.rl-act.mand {{ background:var(--mandatory); color:#fff; }}
.rl-status {{ display:inline-flex; align-items:center; gap:7px; font-size:13px; font-weight:600; color:var(--ink); }}
.rl-status i {{ width:10px; height:10px; border-radius:50%; display:inline-block; }}
/* the Open button sits in the column next to its strip */
div[class*="st-key-open-case-"] button, div[class*="st-key-start-case-"] button {{
    width:100%; font-weight:600; border-radius:3px; border-color:#000; }}

/* ---------- panels ---------- */
div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div > div.rl-panel-mark),
.st-key-ai-panel, .st-key-decision-panel, .st-key-overview-progress, .st-key-overview-matrix,
.st-key-overview-trust {{ background:#FFFFFF; }}
.st-key-ai-panel {{ border-left:4px solid var(--chart) !important; }}

/* ---------- case card ---------- */
.rl-card-head {{ display:grid; grid-template-columns: 8px 1fr; background:#fff; border:1px solid var(--line);
                border-radius:3px; margin: 4px 0 12px; }}
.rl-card-head > .band {{ border-radius:2px 0 0 2px; }}
.rl-card-head > .body {{ padding:16px 20px 14px; }}
.rl-card-head h2 {{ font-size:24px; font-weight:800; line-height:1.25; margin:0 0 6px; padding:0; color:var(--ink); }}
.rl-card-head .meta {{ font-size:14px; color:var(--ink-2); margin-bottom:12px; }}
.rl-card-head .rec {{ display:flex; gap:14px; align-items:center; flex-wrap:wrap; margin-bottom:10px; }}
.rl-card-head .why {{ font-size:15.5px; line-height:1.55; max-width:95ch; color:var(--ink); }}
.rl-card-head .home {{ font-size:14px; color:var(--ink-2); }}
.rl-card-head .home b {{ color:var(--ink); }}

.rl-compare {{ display:flex; gap:28px; flex-wrap:wrap; margin:4px 0 10px; }}
.rl-compare .who {{ font-size:13px; color:var(--ink-2); margin-bottom:6px; }}
div[class*="st-key-place-"] {{ background:#FFFFFF; }}

.st-key-decision-panel [data-testid="stForm"] {{ border:none; padding:0; }}

.st-key-structure-ledger {{ background:#FFFFFF; max-width:760px; }}
.rl-paper {{ background:#FFFFFF; border:1px solid var(--line); box-shadow: 0 1px 0 var(--line), 0 6px 0 -3px #FFFFFF,
             0 6px 0 -2px var(--line); padding:36px 48px; max-width:760px; margin-top:8px; }}
.rl-paper h3 {{ font-size:22px; font-weight:800; margin:0 0 14px; padding:0; }}
.rl-paper p {{ font-size:14.5px; line-height:1.6; margin:0 0 10px; white-space:pre-wrap; max-width:72ch; }}

/* ---------- progress + ledger ---------- */
.rl-bar {{ display:flex; gap:2px; height:14px; margin:10px 0 8px; }}
.rl-bar span {{ display:block; height:100%; border-radius:2px; min-width:3px; }}
.rl-legend {{ display:flex; flex-wrap:wrap; gap:6px 16px; font-size:13.5px; color:var(--ink); }}
.rl-legend i {{ width:10px; height:10px; border-radius:2px; display:inline-block; margin-right:6px; }}
.rl-big {{ font-size:34px; font-weight:800; line-height:1; color:var(--ink); font-variant-numeric:tabular-nums; }}
.rl-big small {{ font-size:15px; font-weight:400; color:var(--ink-2); margin-left:6px; }}
.rl-ledger > div {{ display:grid; grid-template-columns: 112px 1fr; align-items:baseline; gap:14px;
                      padding:9px 0; border-top:1px solid var(--line); }}
.rl-ledger > div:first-child {{ border-top:none; padding-top:2px; }}
.rl-ledger .v {{ font-size:24px; font-weight:800; font-variant-numeric:tabular-nums; color:var(--ink);
                 text-align:right; }}
.rl-ledger .l {{ font-size:14px; color:var(--ink-2); line-height:1.4; }}

/* quotes and text boxes */
mark {{ background:#FFE38F; color:inherit; padding:0 2px; border-radius:2px; }}
.rl-text {{ background:#FBFBFA; border:1px solid var(--line) !important; border-radius:3px !important; }}

/* tabs: heavier active state, like a strip holder */
.stTabs [data-baseweb="tab-list"] {{ gap: 2px; }}
.stTabs [data-baseweb="tab"] p {{ font-weight:600; }}

@media (max-width: 900px) {{
  .rl-strip {{ grid-template-columns: 8px 1fr; }}
  .rl-strip > div:not(.band):not(:nth-child(2)) {{ grid-column: 2; border-left:none; border-top:1px solid var(--line); }}
  .rl-sign .n {{ font-size:34px; }}
}}
@media (prefers-reduced-motion: no-preference) {{
  .rl-array .rl-sign {{ animation: rl-lamp .5s ease-out both; }}
  .rl-array .rl-sign:nth-child(2) {{ animation-delay:.06s }} .rl-array .rl-sign:nth-child(3) {{ animation-delay:.12s }}
  .rl-array .rl-sign:nth-child(4) {{ animation-delay:.18s }} .rl-array .rl-sign:nth-child(5) {{ animation-delay:.24s }}
  .rl-array .rl-sign:nth-child(6) {{ animation-delay:.30s }}
  @keyframes rl-lamp {{ from {{ filter: brightness(.35); }} to {{ filter: none; }} }}
}}
</style>
"""


def sign_array(lane_counts: Counter, n_articles: int, n_docs: int) -> str:
    """The header: a taxiway sign array. Numbers are the cases an expert must decide."""
    d, r = lane_counts.get("definitions", 0), lane_counts.get("requirements", 0)
    o, ref = lane_counts.get("obligations", 0), lane_counts.get("references", 0)
    other = lane_counts.get("other", 0)

    def sign(cls, n, arrow, words, title):
        a = f'<span class="arrow" aria-hidden="true">{arrow}</span>' if arrow else ""
        return (f'<div class="rl-sign {cls}" title="{e(title)}"><div class="n">{n:,}{a}</div>'
                f'<div class="w">{e(words)}</div></div>')

    return (
        '<div class="rl-array" role="list">'
        '<div class="rl-sign location" role="listitem"><div class="brand">RegLens</div>'
        '<div class="w">Regulation consistency review</div></div>'
        + sign("direction", d, "←", "definitions repeat CAR-DEF",
               "Terms defined again in another regulation; most can refer to CAR-DEF")
        + sign("direction", r, "⇄", "requirements repeated across Parts",
               "The same requirement written in two or more Parts")
        + sign("mandatory", o, "", "say ‘shall’ in one Part, ‘should’ in another",
               "Same requirement, different obligation: the expert decides which is intended")
        + sign("direction", ref, "↻", "references to old Part numbers",
               "References that no longer identify one document")
        + sign("quiet", other, "", "references to CARs not loaded",
               "Shown for completeness; RegLens cannot check them")
        + '</div>'
        f'<p class="rl-under">RegLens read {n_docs} GCAA documents ({n_articles:,} articles) and found where they '
        'repeat or contradict each other. Each case gets one recommendation that cites the regulation and article, '
        'and every quote is matched word for word against its PDF. The expert decides; official text is never '
        'changed.</p>'
    )


def action_sign(action: str) -> str:
    arrow, words = ACTIONS.get(action, ("", action or ""))
    return f'<span class="rl-act"><b aria-hidden="true">{arrow}</b>{e(words)}</span>'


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
        f'<div class="band" style="background:{color}"></div>'
        f'<div><div class="lane">{e(lane_name)}</div><div class="t">{e(case.get("title") or case.get("id"))}</div>'
        f'<div class="s">{e(case.get("label", ""))}</div></div>'
        f'<div class="codes">{codes}</div>'
        f'<div>{action_sign(case.get("action"))}</div>'
        f'<div>{status_dot(status)}</div>'
        '</div>'
    )


def card_head(case: dict, home_label: str) -> str:
    color, lane_name = LANES.get(case.get("lane"), LANES["other"])
    n = len(case.get("places") or [])
    return (
        f'<div class="rl-card-head"><div class="band" style="background:{color}"></div><div class="body">'
        f'<h2>{e(case.get("title") or case.get("id"))}</h2>'
        f'<div class="meta">{e(lane_name)}: {e(case.get("label", ""))}, in {n} place{"s" if n != 1 else ""}</div>'
        f'<div class="rec">{action_sign(case.get("action"))}'
        f'<span class="home">Single source: <b>{e(home_label)}</b></span></div>'
        f'<div class="why">{e(case.get("reason") or "")}</div>'
        '</div></div>'
    )


def compare_signs(tool_action: str, ai_action: str) -> str:
    return ('<div class="rl-compare"><div><div class="who">RegLens recommends</div>' + action_sign(tool_action)
            + '</div><div><div class="who">The AI suggests</div>' + action_sign(ai_action) + '</div></div>')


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
    cells = base.mark_rect(cornerRadius=3, stroke="#FFFFFF", strokeWidth=3).encode(
        color=alt.condition(
            alt.datum.cases > 0,
            alt.Color("cases:Q", scale=alt.Scale(range=["#CCE0F7", "#0E3D7E"], domain=[1, vmax], type="sqrt"),
                      legend=None),
            alt.value("#F1F3F1")),
    )
    labels = base.mark_text(fontSize=15, fontWeight=700, font="Overpass").encode(
        text=alt.condition(alt.datum.cases > 0, alt.Text("cases:Q"), alt.value("")),
        color=alt.condition(alt.datum.cases > vmax * 0.35, alt.value("#FFFFFF"), alt.value(INK)),
    )
    return (cells + labels).properties(height=330).configure_view(stroke=None).configure_axis(
        domain=False, ticks=False, labelFont="Overpass", labelFontSize=13, labelColor=INK,
        labelFontWeight=600).configure(background="transparent")
