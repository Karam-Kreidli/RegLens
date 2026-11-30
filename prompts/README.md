# RegLens prompt kit

These five prompts work by copy and paste in an **approved, in-house assistant**. The published CAR text is public; unpublished drafts, reviewer notes and API keys must stay in approved systems. AI output is a proposal for an expert, never an edit to the official regulations.

## Choose a prompt

| Prompt | Use it when |
| --- | --- |
| [recommend.md](recommend.md) | One detected case needs an action and reason. |
| [unify_wording.md](unify_wording.md) | An expert wants candidate common wording and references. |
| [obligation.md](obligation.md) | Two places use different obligation strengths, such as `shall` and `should`. |
| [definition.md](definition.md) | A local definition differs from CAR-DEF or a term is repeated. |
| [draft_check.md](draft_check.md) | A new article needs checking against existing articles before issue. |

## Copy-paste workflow

1. Open the chosen Markdown prompt and replace `{case_title}`, `{action}`, `{home}`, `{reason}` and `{places}`. For each place, include the regulation, article or term number, PDF page if known, and full article text. Copy source text exactly, including line breaks. Do not include confidential material in an unapproved assistant.
2. Paste the filled prompt into the approved assistant. Request the JSON object and short summary. If it invents a citation or cannot establish scope, ask it to correct the output or mark the point as insufficient information.
3. Check every quoted passage against the loaded article and PDF page. Compare the suggested action, home and wording with the cited texts. The expert records accept, modify or reject and the reason in RegLens.

## What the output means

`action` is a recommendation among cross-reference, move to common, harmonize wording, keep with justification and correct reference. `proposed_text` is always a **DRAFT**. `expert_checks` lists decisions the assistant could not make. A blank proposed text is appropriate when the sources disagree on a legal value or the force of `shall` versus `should`.

RegLens's `ai_assist.py` fills these prompts and checks exact `citations[{article_id, quote}]` automatically. With no API key it prints a filled manual prompt. Cached drafts are reused only while their case evidence and prompt hash match.

For an offline run, leave `REGLENS_LLM_API_KEY` empty in the local `.env`; the app offers a filled prompt and keeps cached drafts available. For a live run on the approved vLLM/SGLang server, set `REGLENS_LLM_BASE_URL`, `REGLENS_LLM_API_KEY`, and `REGLENS_LLM_MODEL` as described in the repository README. Never commit `.env`.

The two-page [PDF guide](RegLens_prompt_guide.pdf) is the submission copy of this README. To rebuild it after editing the instructions, install `reportlab` and run `python prompts/build_guide.py`.
