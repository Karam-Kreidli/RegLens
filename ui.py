"""Presentation helpers for the RegLens regulatory review workbench.

A restrained briefing header, compact case rows and clear evidence cards keep the
source material in focus. Helpers return HTML strings or Altair charts; app.py
decides where they go.
"""
from __future__ import annotations

import html
import re
from collections import Counter

INK = "#1D333A"
INK_2 = "#52666A"
APRON = "#F4F6F3"
LINE = "#D7E0DC"
SIGN_BLACK = "#183D47"
SIGN_YELLOW = "#C99B55"
MANDATORY_RED = "#A64E49"
CHART_BLUE = "#276977"

# Lane identity: band colour + plain name. Validated as a categorical set (dataviz validator, light);
# the yellow sits below 3:1 on white, so every band is always shown with its text label.
LANES = {
    "definitions": ("#427D91", "Definition"),
    "requirements": ("#3F7D69", "Requirement"),
    "obligations": ("#B35D51", "Shall / should"),
    "references": ("#B3894F", "Reference"),
    "other": ("#85918E", "Not checked"),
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
    "to review": ("#9AA9A6", "To review"),
    "accepted": ("#377A61", "Accepted"),
    "modified": ("#427D91", "Modified"),
    "rejected": ("#B35D51", "Rejected"),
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


CSS = """
<style>
:root {
  --ink:#1D333A; --muted:#52666A; --line:#D7E0DC; --deep:#183D47;
  --teal:#276977; --teal-soft:#E8F1EF; --sand:#F4F6F3; --gold:#C99B55;
  --paper:#FFFFFF; --red:#A64E49;
}
html, body, [data-testid="stAppViewContainer"] { background:var(--sand); }
.block-container { padding-top:1.45rem; padding-bottom:4rem; max-width:1320px; }
header[data-testid="stHeader"] { background:transparent; }
[data-testid="stHeaderActionElements"] { display:none !important; }
[data-testid="stSidebar"] { background:#EFF3F0; border-right:1px solid var(--line); }
[data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 { color:var(--ink); }

/* Header: a briefing panel, not a billboard. */
.rl-hero { position:relative; display:grid; grid-template-columns:minmax(0,1.25fr) minmax(290px,.8fr);
  gap:48px; align-items:stretch; overflow:hidden; padding:38px 44px; margin-bottom:20px;
  color:#F4F7F5; background:var(--deep); border:1px solid #13323B; border-radius:16px;
  box-shadow:0 14px 30px rgba(20,48,55,.10); }
.rl-hero::before { content:""; position:absolute; left:0; top:0; bottom:0; width:5px; background:var(--gold); }
.rl-hero .eyebrow { color:#ADC8CA; font-size:11px; font-weight:700; letter-spacing:.16em;
  text-transform:uppercase; margin-bottom:17px; }
.rl-hero .brand { display:flex; align-items:center; gap:11px; font-size:15px; font-weight:700;
  letter-spacing:.01em; margin-bottom:18px; }
.rl-hero .brandmark { display:inline-grid; place-items:center; width:28px; height:28px;
  background:#D5AD72; border-radius:6px; flex:none; }
.rl-hero .brandmark svg { width:21px; height:21px; display:block; }
.rl-hero .brand span:last-child { color:#AFC6C8; font-weight:400; }
.rl-hero h1 { max-width:13ch; margin:0; padding:0; color:#FFFFFF; font-family:Georgia,serif;
  font-size:clamp(32px,3.3vw,48px); font-weight:400; line-height:1.1; letter-spacing:-.035em; }
.rl-hero h1 em { color:#D9BC8D; font-weight:400; }
.rl-hero p { color:#C6D6D5; font-size:15px; line-height:1.55; max-width:53ch; margin:17px 0 0; }
.rl-hero-side { border-left:1px solid rgba(229,241,239,.19); padding-left:34px; display:flex;
  flex-direction:column; justify-content:center; }
.rl-hero-total { display:flex; align-items:baseline; gap:13px; padding-bottom:17px;
  border-bottom:1px solid rgba(229,241,239,.19); }
.rl-hero-total strong { font-size:clamp(52px,5vw,72px); line-height:1; font-weight:600;
  letter-spacing:-.065em; font-variant-numeric:tabular-nums; }
.rl-hero-total span { color:#C6D6D5; font-size:14px; line-height:1.35; max-width:8ch; }
.rl-hero-metrics { display:grid; grid-template-columns:1fr 1fr; gap:13px 20px; padding:18px 0; }
.rl-hero-metrics div { display:flex; flex-direction:column; gap:3px; }
.rl-hero-metrics b { font-size:22px; font-weight:600; font-variant-numeric:tabular-nums; }
.rl-hero-metrics span { color:#B8CCCB; font-size:12px; line-height:1.25; }
.rl-hero-scope { border-top:1px solid rgba(229,241,239,.19); padding-top:12px;
  color:#AFC6C8; font-size:12px; letter-spacing:.025em; }
.rl-hero.compact { display:flex; justify-content:space-between; align-items:center; gap:20px;
  padding:15px 23px; border-radius:11px; box-shadow:none; }
.rl-hero.compact .brand { margin:0; }
.rl-hero.compact .eyebrow { margin:0; }
.rl-hero.compact .meta { display:flex; gap:22px; color:#C6D6D5; font-size:13px; }
.rl-hero.compact .meta b { color:#FFFFFF; font-weight:600; }

/* Navigation and controls. */
div[role="tablist"] { width:100%; max-width:100%; gap:23px; padding:0; margin:0 0 13px;
  background:transparent; border-bottom:1px solid var(--line) !important; border-radius:0;
  overflow-x:auto; }
[data-testid="stTab"] { height:auto !important; padding:9px 1px 12px !important; margin:0 !important;
  background:transparent !important; border-radius:0 !important; white-space:nowrap; }
[data-testid="stTab"][aria-selected="true"] { box-shadow:inset 0 -2px var(--teal) !important; }
[data-testid="stTab"] p { font-size:13px !important; font-weight:600 !important;
  color:var(--muted) !important; }
[data-testid="stTab"][aria-selected="true"] p { color:var(--deep) !important; }
.react-aria-SelectionIndicator { display:none !important; }
.stButton button, .stDownloadButton button, [data-testid="stFormSubmitButton"] button {
  border-radius:8px !important; font-weight:600; padding-left:16px; padding-right:16px;
  box-shadow:none; transition:border-color .16s ease, background-color .16s ease, transform .16s ease; }
.stButton button:hover, .stDownloadButton button:hover { transform:translateY(-1px); }
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {
  background:var(--teal) !important; border-color:var(--teal) !important;
}
[data-testid="stBaseButton-primary"]:hover,
[data-testid="stBaseButton-primaryFormSubmit"]:hover { background:#1C535F !important; }
input, textarea, [data-baseweb="select"] { border-radius:8px !important; }
div[data-testid="stVerticalBlockBorderWrapper"] { border-radius:12px !important; }
.st-key-ai-panel, .st-key-decision-panel, .st-key-overview-progress, .st-key-overview-matrix,
.st-key-overview-trust, .st-key-structure-ledger, div[class*="st-key-place-"],
div[class*="st-key-draft-hit-"] { background:var(--paper); border-color:var(--line) !important; }
.st-key-ai-panel { border-top:3px solid var(--teal) !important; }
.st-key-decision-panel { border-top:3px solid var(--gold) !important; }
.st-key-decision-panel [data-testid="stForm"] { border:none; padding:0; }
[data-testid="stAlert"] { border-radius:9px; }

/* Section headings and evidence. */
.rl-h { font-family:Georgia,serif; font-size:23px; font-weight:400; letter-spacing:-.02em;
  margin:2px 0 6px; color:var(--ink); }
.rl-sub { color:var(--muted); font-size:14px; line-height:1.55; max-width:78ch; margin:0 0 15px; }
mark { color:inherit; background:#F6DFAC; padding:1px 2px; border-radius:2px; }
.rl-text { background:#F5F7F5 !important; border:1px solid #E9EEEA !important;
  border-radius:7px !important; }

/* Review queue: compact, scannable rows. */
.rl-strip { display:grid; grid-template-columns:minmax(0,3fr) minmax(0,2fr) minmax(170px,1.1fr) 95px;
  align-items:center; gap:20px; padding:13px 17px; margin:4px 0; background:var(--paper);
  border:1px solid var(--line); border-left:3px solid var(--lane); border-radius:9px;
  transition:border-color .18s ease, box-shadow .18s ease, transform .18s ease; }
.rl-strip:hover { border-color:#A6C3BF; border-left-color:var(--lane);
  box-shadow:0 6px 16px rgba(27,65,67,.07); transform:translateY(-1px); }
.rl-strip.is-open { background:#FBFDFC; }
.rl-strip > div { min-width:0; }
.rl-strip .lane, .rl-card-head .lane { display:inline-flex; align-items:center; gap:7px;
  font-size:11px; font-weight:700; color:var(--muted); text-transform:uppercase; letter-spacing:.085em; }
.rl-strip .lane i, .rl-card-head .lane i { width:7px; height:7px; border-radius:2px; display:inline-block; }
.rl-strip .t { display:-webkit-box; -webkit-box-orient:vertical; -webkit-line-clamp:2;
  overflow:hidden; margin-top:4px; color:var(--ink); font-size:15px; line-height:1.34; font-weight:600; }
.rl-strip .s { margin-top:3px; color:var(--muted); font-size:12px; }
.rl-strip .codes { color:var(--muted); font-size:12px; line-height:1.55;
  border-left:1px dashed var(--line); padding-left:12px; }
.rl-strip .codes span { display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.rl-starter { min-height:105px; padding:13px 16px; margin:4px 0; background:var(--paper);
  border:1px solid var(--line); border-left:3px solid var(--lane); border-radius:9px; }
.rl-starter .t { display:-webkit-box; -webkit-box-orient:vertical; -webkit-line-clamp:2;
  overflow:hidden; margin:5px 0 9px; color:var(--ink); font-size:15px; line-height:1.32;
  font-weight:600; }
.rl-starter .foot { display:flex; align-items:center; gap:13px; color:var(--muted); font-size:12px; }
.rl-starter .lane { display:inline-flex; align-items:center; gap:7px; color:var(--muted);
  text-transform:uppercase; letter-spacing:.085em; font-size:11px; font-weight:700; }
.rl-starter .lane i { width:7px; height:7px; border-radius:2px; }
.rl-act { display:inline-flex; align-items:center; gap:7px; width:fit-content; padding:5px 9px;
  color:#79532E; background:#F8F2E8; border:1px solid #EAD9C0; border-radius:5px;
  font-size:12px; font-weight:600; line-height:1.25; }
.rl-act b { font-size:14px; color:#A2713C; }
.rl-act.mand { color:#8D403C; background:#FBF0ED; border-color:#EACFC9; }
.rl-act.mand b { color:#A64E49; }
.rl-status { display:inline-flex; align-items:center; gap:7px; color:var(--ink);
  font-size:12px; white-space:nowrap; }
.rl-status i { width:7px; height:7px; border-radius:50%; display:inline-block; }
div[class*="st-key-open-case-"] button, div[class*="st-key-start-case-"] button { width:100%; }

/* Case dossier. */
.rl-card-head { background:#FBFCFA; border:1px solid var(--line); border-left:4px solid var(--lane);
  border-radius:10px; padding:23px 27px; margin:6px 0 18px; }
.rl-card-head h2 { color:var(--ink); font-family:Georgia,serif; font-size:29px;
  font-weight:400; line-height:1.2; letter-spacing:-.025em; margin:8px 0 14px; padding:0; }
.rl-card-head .rec { display:flex; align-items:center; flex-wrap:wrap; gap:12px; margin-bottom:14px; }
.rl-card-head .home { color:var(--muted); font-size:13px; }
.rl-card-head .home b { color:var(--ink); font-weight:600; }
.rl-card-head .why { color:var(--ink); font-size:14px; line-height:1.55; max-width:90ch; }
.rl-compare { display:flex; gap:17px; flex-wrap:wrap; align-items:center; margin:8px 0 14px; }
.rl-compare > div { display:flex; align-items:center; gap:7px; }
.rl-compare .who { color:var(--muted); font-size:12px; font-weight:600; }

/* Review summary and proposal documents. */
.rl-bar { display:flex; gap:2px; height:7px; margin:13px 0 11px; background:#E8EEEB;
  border-radius:7px; overflow:hidden; }
.rl-bar span { display:block; height:100%; min-width:3px; }
.rl-legend { display:flex; flex-wrap:wrap; gap:5px 15px; color:var(--muted); font-size:12px; }
.rl-legend i { display:inline-block; width:7px; height:7px; border-radius:50%; margin-right:5px; }
.rl-big { color:var(--ink); font-size:42px; line-height:1; font-weight:600;
  font-variant-numeric:tabular-nums; letter-spacing:-.05em; }
.rl-big small { color:var(--muted); font-size:13px; font-weight:400; margin-left:8px; letter-spacing:0; }
.rl-ledger > div { display:grid; grid-template-columns:115px 1fr; align-items:baseline;
  gap:16px; padding:9px 0; border-bottom:1px solid var(--line); }
.rl-ledger > div:last-child { border-bottom:none; }
.rl-ledger .v { color:var(--teal); font-size:27px; font-weight:600; font-variant-numeric:tabular-nums; }
.rl-ledger .l { color:var(--ink); font-size:13px; line-height:1.45; }
.rl-paper { max-width:770px; padding:34px 40px; margin-top:8px; background:#FFFFFF;
  border:1px solid var(--line); border-radius:9px; box-shadow:0 8px 18px rgba(27,65,67,.05); }
.rl-paper h3 { color:var(--ink); font-family:Georgia,serif; font-size:25px;
  font-weight:400; margin:0 0 14px; padding:0; }
.rl-paper p { color:var(--ink); font-size:14px; line-height:1.6; margin:0 0 10px;
  white-space:pre-wrap; max-width:72ch; }

@media (max-width: 950px) {
  .rl-hero { grid-template-columns:1fr; gap:23px; padding:30px 28px; }
  .rl-hero-side { border-left:0; border-top:1px solid rgba(229,241,239,.19);
    padding:20px 0 0; }
  .rl-strip { grid-template-columns:minmax(0,2fr) minmax(0,1fr); }
  .rl-hero.compact { flex-wrap:wrap; }
}
@media (max-width: 600px) {
  .block-container { padding-left:1rem; padding-right:1rem; }
  .rl-hero { padding:25px 22px; }
  .rl-hero h1 { font-size:35px; }
  .rl-hero.compact .meta { gap:10px; flex-wrap:wrap; }
  .rl-strip { grid-template-columns:1fr; gap:8px; }
  .rl-card-head { padding:20px; }
  .rl-card-head h2 { font-size:24px; }
  .rl-paper { padding:22px; }
}
@media (prefers-reduced-motion: reduce) {
  .rl-strip, .stButton button, .stDownloadButton button { transition:none; }
  .rl-strip:hover, .stButton button:hover, .stDownloadButton button:hover { transform:none; }
}
</style>
"""


DARK_CSS = """
<style>
:root {
  --ink:#E6EFEC; --muted:#A9BFBD; --line:#365159; --deep:#1C414A;
  --teal:#7CC8C1; --teal-soft:#203A3D; --sand:#101C21; --gold:#D9AD72;
  --paper:#1B2C32; --red:#E28C80;
  color-scheme:dark;
}
html, body, .stApp, [data-testid="stAppViewContainer"] {
  background:var(--sand) !important; color:var(--ink) !important;
}
[data-testid="stHeader"] { background:var(--sand) !important; }
[data-testid="stExpandSidebarButton"], [data-testid="stExpandSidebarButton"] span,
[data-testid="stCollapseSidebarButton"], [data-testid="stCollapseSidebarButton"] span {
  color:var(--ink) !important;
}
[data-testid="stSidebar"] { background:#15282E !important; border-color:var(--line) !important; }
[data-testid="stSidebar"] *, [data-testid="stMarkdownContainer"],
[data-testid="stWidgetLabel"], [data-testid="stCaptionContainer"] { color:var(--ink); }
[data-testid="stSidebar"] [data-testid="stExpander"] details {
  background:#1A2E35 !important; border-color:#4B666C !important;
}
[data-testid="stSidebar"] [data-testid="stExpander"] summary {
  background:#233D45 !important; color:var(--ink) !important;
}
[data-testid="stSidebar"] [data-testid="stExpander"] summary:hover {
  background:#2C4B53 !important;
}
[data-testid="stSidebar"] [data-testid="stExpander"] summary * { color:var(--ink) !important; }
[data-testid="stSidebar"] [data-testid="stExpanderDetails"] {
  background:#1A2E35 !important; border-color:#4B666C !important;
}
[data-testid="stSidebar"] .stMarkdown code {
  background:#2D4750 !important; color:#E6EFEC !important;
  border:1px solid #4B666C !important;
}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
  opacity:1 !important; color:#B7C9C7 !important;
}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] * {
  color:#B7C9C7 !important;
}
[data-testid="stSidebar"] [data-testid="stSpinner"] *,
[data-testid="stSidebar"] [data-testid="stSpinner"] svg {
  color:var(--ink) !important;
}
[data-testid="stSidebar"] [data-testid="stSpinnerIcon"] {
  border-top-color:var(--teal) !important;
  border-right-color:rgba(124,200,193,.25) !important;
  border-bottom-color:rgba(124,200,193,.25) !important;
  border-left-color:rgba(124,200,193,.25) !important;
}
[data-testid="stFileUploaderDropzone"] {
  background:#20353C !important; border-color:var(--line) !important;
}
[data-testid="stFileUploaderDropzone"] button {
  background:#2A434A !important; color:var(--ink) !important; border-color:var(--line) !important;
}
[data-testid="stFileUploaderDropzone"] span, [data-testid="stFileUploaderDropzone"] p {
  color:var(--muted) !important;
}
[data-testid="stCaptionContainer"] { opacity:1 !important; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * { color:var(--muted) !important; }
[data-testid="stExpander"] details, [data-testid="stExpander"] summary,
[data-testid="stExpanderDetails"] {
  background:var(--paper) !important; border-color:var(--line) !important;
}
[data-testid="stExpander"] summary:hover { background:#263F46 !important; }
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary * {
  color:var(--ink) !important;
}
div[role="tablist"] { border-color:var(--line) !important; }
[data-testid="stTab"][aria-selected="true"] p { color:var(--ink) !important; }
.rl-hero { background:#1C414A; border-color:#31545C; box-shadow:0 14px 30px rgba(0,0,0,.18); }
.rl-hero h1, .rl-hero .meta b { color:#F6F8F5; }
.rl-hero p { color:#C9DBD8; }
.rl-starter, .rl-strip, .rl-card-head, .rl-paper {
  background:var(--paper); border-color:var(--line);
}
.rl-starter, .rl-strip, .rl-card-head { border-left-color:var(--lane); }
.rl-strip:hover { border-color:#6FA5A5; border-left-color:var(--lane);
  box-shadow:0 6px 18px rgba(0,0,0,.22); }
.rl-strip.is-open { background:#233A40; }
.rl-act { color:#F1CEA0; background:#3B332B; border-color:#70563B; }
.rl-act b { color:#E0B67E; }
.rl-act.mand { color:#F0B5AA; background:#3E2D2C; border-color:#76514B; }
.rl-act.mand b { color:#F0B5AA; }
.rl-text { background:#203238 !important; border-color:var(--line) !important; }
mark { color:#18262B !important; background:#E5BF7D !important; }
.rl-bar { background:#344B50; }
.rl-ledger .v { color:#8DD0C9; }
.rl-paper { box-shadow:0 8px 18px rgba(0,0,0,.16); }
.rl-paper h3, .rl-paper p { color:var(--ink); }
.st-key-ai-panel, .st-key-decision-panel, .st-key-overview-progress,
.st-key-overview-matrix, .st-key-overview-trust, .st-key-structure-ledger,
div[class*="st-key-place-"], div[class*="st-key-draft-hit-"],
[data-testid="stVerticalBlockBorderWrapper"] {
  background:var(--paper) !important; border-color:var(--line) !important;
}
.st-key-ai-panel { border-top-color:var(--teal) !important; }
.st-key-decision-panel { border-top-color:var(--gold) !important; }
.stButton button, .stDownloadButton button, [data-testid="stFormSubmitButton"] button,
[data-testid="stPopover"] button {
  background:#24383F !important; color:var(--ink) !important; border-color:var(--line) !important;
}
.stButton button:hover, .stDownloadButton button:hover,
[data-testid="stFormSubmitButton"] button:hover { background:#2C474E !important; border-color:#6FA5A5 !important; }
button[data-testid="stBaseButton-primary"]:not(:disabled),
button[data-testid="stBaseButton-primaryFormSubmit"]:not(:disabled) {
  background:#6FB7B2 !important; color:#10252B !important;
  border-color:#6FB7B2 !important; }
[data-testid="stBaseButton-primary"] *,
[data-testid="stBaseButton-primaryFormSubmit"] * { color:#10252B !important; }
button[data-testid="stBaseButton-primary"]:not(:disabled):hover,
button[data-testid="stBaseButton-primaryFormSubmit"]:not(:disabled):hover {
  background:#91D0C9 !important;
}
.stButton button:disabled, .stDownloadButton button:disabled,
[data-testid="stFormSubmitButton"] button:disabled {
  background:#1C2D33 !important; color:#7D9796 !important;
  border-color:#31474E !important; cursor:not-allowed;
}
input, textarea, [data-testid="stTextInputRootElement"],
[data-testid="stTextArea"] > div, .react-aria-ComboBox [role="group"],
.react-aria-ComboBox button, [data-baseweb="select"] > div, [data-baseweb="base-input"] {
  background:#23383F !important; color:var(--ink) !important; border-color:var(--line) !important;
}
input::placeholder, textarea::placeholder { color:#9EB6B4 !important; opacity:1; }
[data-baseweb="select"] *, [data-baseweb="radio"] *, [data-baseweb="checkbox"] * {
  color:var(--ink) !important;
}
[data-baseweb="popover"], [data-baseweb="menu"], [role="listbox"] {
  background:#23383F !important; color:var(--ink) !important;
}
[role="listbox"] [role="option"], [role="listbox"] [role="option"] * {
  color:var(--ink) !important;
}
[role="listbox"] [role="option"][data-focused="true"],
[role="listbox"] [role="option"]:hover { background:#365159 !important; }
[data-testid="stAlertContainer"], [data-testid^="stAlertContent"] {
  background:#263B40 !important; color:var(--ink) !important;
}
[data-testid="stAlertContentSuccess"] { background:#234139 !important; }
[data-testid="stAlertContentWarning"] { background:#453A2D !important; }
[data-testid="stAlertContentError"] { background:#492F32 !important; }
[data-testid^="stAlertContent"] * { color:var(--ink) !important; }
[data-testid="stForm"] { background:var(--paper) !important; border-color:var(--line) !important; }
.st-key-decision-panel [data-testid="stForm"] { background:transparent !important; border:0 !important; }
[data-testid="stMetricDelta"] { background:#24443F !important; color:#A4E2CA !important; }
[data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Down"]) {
  background:#4A3034 !important; color:#F2B2AA !important;
}
[data-testid="stMetricDelta"] * { color:inherit !important; }
[data-testid="stCode"] pre, [data-testid="stCode"] pre > div {
  background:#203238 !important; color:var(--ink) !important;
}
[data-testid="stCode"] pre { border:1px solid var(--line) !important; }
[data-testid="stCode"] code, [data-testid="stCode"] code span {
  color:var(--ink) !important;
}
[data-testid="stJson"] .react-json-view {
  background:#203238 !important; color:var(--ink) !important;
  border:1px solid var(--line) !important; border-radius:7px;
  padding:10px 12px;
}
[data-testid="stJson"] .react-json-view * { color:var(--ink) !important; }
[data-testid="stElementToolbarButtonContainer"] {
  background:#253C43 !important; color:var(--ink) !important;
  border:1px solid var(--line) !important;
}
[data-testid="stElementToolbarButtonContainer"] button,
[data-testid="stElementToolbarButtonContainer"] svg { color:var(--ink) !important; }
/* Dataframe is inverted above; pre-invert its toolbar so the result stays dark. */
[data-testid="stDataFrame"] [data-testid="stElementToolbarButtonContainer"] {
  background:#F1F4F0 !important; color:#1D333A !important;
  border:1px solid #DDE6E1 !important;
}
[data-testid="stDataFrame"] [data-testid="stElementToolbarButtonContainer"] button,
[data-testid="stDataFrame"] [data-testid="stElementToolbarButtonContainer"] svg {
  color:#1D333A !important;
}
[data-testid="stDataFrame"] [data-testid="search-input"] {
  background:#F1F4F0 !important; color:#1D333A !important;
  border-color:#DDE6E1 !important;
}
[data-testid="stDataFrameColumnVisibilityMenu"] {
  background:#24383F !important; color:var(--ink) !important;
  border:1px solid var(--line) !important;
}
[data-testid="stDataFrameColumnVisibilityMenu"] label,
[data-testid="stDataFrameColumnVisibilityMenu"] label * {
  color:var(--ink) !important;
}
[data-testid="stDataFrameColumnVisibilityMenu"] label:hover {
  background:#2C474E !important;
}
[data-testid="stFullScreenFrame"] { background:var(--sand) !important; }
.vg-tooltip, .vg-tooltip * {
  background:#24383F !important; color:var(--ink) !important;
  border-color:var(--line) !important;
}
[data-testid="stPopoverBody"], [data-testid="stTooltipContent"] {
  background:#24383F !important; color:var(--ink) !important;
  border:1px solid var(--line) !important;
}
[data-testid="stPopoverBody"] *, [data-testid="stTooltipContent"] * {
  color:var(--ink) !important;
}
[data-testid="stTooltipIcon"] button { color:var(--muted) !important; }
[data-testid="stTooltipIcon"] svg { stroke:var(--muted) !important; }
[data-testid="stDataFrame"] { filter:invert(.88) hue-rotate(180deg); }
</style>
"""


def sign_array(lane_counts: Counter, n_articles: int, n_docs: int, compact: bool = False) -> str:
    """A compact briefing header with the four review lanes and corpus scope."""
    definitions = lane_counts.get("definitions", 0)
    requirements = lane_counts.get("requirements", 0)
    obligations = lane_counts.get("obligations", 0)
    references = lane_counts.get("references", 0)
    total = definitions + requirements + obligations + references
    brand = (
        '<div class="brand"><span class="brandmark" aria-hidden="true">'
        '<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<path d="M8 1.5h8l3.5 21h-15L8 1.5Z" fill="#173A43"/>'
        '<path d="M12 4v2m0 3v2m0 3v2m0 3v1" stroke="#D5AD72" '
        'stroke-width="1.5" stroke-linecap="round"/>'
        '<path d="M6 19h2.5m7 0H18" stroke="#D5AD72" stroke-width="1.2"/>'
        '</svg></span>RegLens <span>/ regulatory review</span></div>'
    )
    if compact:
        return (
            '<div class="rl-hero compact">' + brand
            + '<div class="meta">'
            f'<span><b>{total:,}</b> review cases</span>'
            f'<span><b>{n_docs:,}</b> loaded regulations</span>'
            f'<span><b>{n_articles:,}</b> source entries</span>'
            '</div></div>'
        )
    return (
        '<div class="rl-hero"><div class="rl-hero-main">'
        '<div class="eyebrow">UAE civil aviation / review workbench</div>'
        + brand
        + '<h1>Review the rules <em>in context.</em></h1>'
        '<p>Compare the wording, follow the affected articles and prepare a proposal. '
        'Each case points back to its loaded source text and recorded PDF page. '
        'Official regulations stay untouched.</p></div>'
        '<div class="rl-hero-side">'
        f'<div class="rl-hero-total"><strong>{total:,}</strong><span>cases to examine</span></div>'
        '<div class="rl-hero-metrics">'
        f'<div><b>{definitions:,}</b><span>definition cases</span></div>'
        f'<div><b>{requirements:,}</b><span>repeated requirements</span></div>'
        f'<div><b>{obligations:,}</b><span>obligation differences</span></div>'
        f'<div><b>{references:,}</b><span>references to check</span></div>'
        '</div>'
        f'<div class="rl-hero-scope">{n_articles:,} source entries across {n_docs:,} loaded regulations</div>'
        '</div></div>'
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
        f'<div class="rl-strip{" is-open" if is_open else ""}" style="--lane:{color}">'
        f'<div><div class="lane"><i style="background:{color}"></i>{e(lane_name)}</div>'
        f'<div class="t">{e(case.get("title") or case.get("id"))}</div>'
        f'<div class="s">{e(case.get("label", ""))}</div></div>'
        f'<div class="codes">{codes}</div>'
        f'<div>{action_sign(case.get("action"), case.get("lane") == "obligations")}</div>'
        f'<div>{status_dot(status)}</div>'
        '</div>'
    )


def starter(case: dict) -> str:
    """Short entry point for the overview; details live in the case dossier."""
    color, lane_name = LANES.get(case.get("lane"), LANES["other"])
    places = len(case.get("places") or [])
    place_label = f"{places} place{'s' if places != 1 else ''}"
    return (
        f'<div class="rl-starter" style="--lane:{color}">'
        f'<div class="lane"><i style="background:{color}"></i>{e(lane_name)}</div>'
        f'<div class="t">{e(case.get("title") or case.get("id"))}</div>'
        f'<div class="foot">{action_sign(case.get("action"), case.get("lane") == "obligations")}'
        f'<span>{place_label}</span></div></div>'
    )


def card_head(case: dict, home_label: str) -> str:
    color, lane_name = LANES.get(case.get("lane"), LANES["other"])
    n = len(case.get("places") or [])
    return (
        f'<div class="rl-card-head" style="--lane:{color}"><div class="lane">'
        f'<i style="background:{color}"></i>{e(lane_name)}: '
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
    return (f'<div class="rl-big">{decided:,}<small>of {total:,} cases with a recorded decision</small></div>'
            f'<div class="rl-bar" role="img" aria-label="{decided} of {total} decided">{bar}</div>'
            f'<div class="rl-legend">{legend}</div>')


def ledger(items: list[tuple[str, str]]) -> str:
    return '<div class="rl-ledger">' + "".join(
        f'<div><div class="v">{e(v)}</div><div class="l">{e(label)}</div></div>' for v, label in items) + '</div>'


def pair_matrix(cases: list[dict], dark: bool = False):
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
    cells = base.mark_rect(cornerRadius=5, stroke="#1B2C32" if dark else "#FFFFFF", strokeWidth=4).encode(
        color=alt.condition(
            alt.datum.cases > 0,
            alt.Color("cases:Q", scale=alt.Scale(range=["#355B60", "#82CAC2"] if dark
                                                    else ["#DDEAE6", "#1D5A67"],
                                                 domain=[1, vmax], type="sqrt"),
                      legend=None),
            alt.value("#283E44" if dark else "#EFF3F0")),
    )
    labels = base.mark_text(fontSize=15, fontWeight=600, font="Segoe UI").encode(
        text=alt.condition(alt.datum.cases > 0, alt.Text("cases:Q"), alt.value("")),
        color=alt.condition(alt.datum.cases > vmax * 0.35,
                            alt.value("#10252B" if dark else "#FFFFFF"),
                            alt.value("#E6EFEC" if dark else INK)),
    )
    return (cells + labels).properties(height=330).configure_view(stroke=None).configure_axis(
        domain=False, ticks=False, labelFont="Segoe UI", labelFontSize=13,
        labelColor="#E6EFEC" if dark else INK,
        labelFontWeight=600).configure(background="transparent")
