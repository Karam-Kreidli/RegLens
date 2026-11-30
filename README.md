# RegLens

GCAA "Innovation Takes Flight" · RegLens challenge (Safety sector).

RegLens reads the Civil Aviation Regulations (CARs), splits them into articles, and finds four kinds of problems: conflicting values, duplicate or divergent definitions, broken references, and duplicate or overlapping requirements. Each finding cites the regulation and article number, quotes the source text verbatim, and recommends an action. An expert reviews every finding. Official text is never modified.

## Run

```bash
pip install -r requirements.txt
python ingest.py data/raw/*          # regulations -> data/articles.json
python run_pipeline.py               # articles -> data/findings.json (+ references, similarity, terms)
python run_pipeline.py --mock        # same, on the fictional test data
python evaluate.py                   # recall vs data/expert_labels.csv
streamlit run app.py                 # expert review screen
```

## Qwen AI drafting

RegLens can call `Qwen/Qwen3.8-27B-FP8` through an OpenAI-compatible chat endpoint. The team VM URL is in `.env.example`; a different hosting service needs its own base URL. The [model repository](https://huggingface.co/Qwen/Qwen3.8-27B-FP8) provides the weights, but its page currently shows no Hugging Face Inference Provider for this exact FP8 model. A Hugging Face token alone therefore does not make the default router serve it.

1. Copy `.env.example` to `.env` in the repository root. Keep `.env` local; Git ignores it.
2. Set `REGLENS_LLM_BASE_URL` to the hosting service's OpenAI-compatible `/v1` URL, `REGLENS_LLM_API_KEY` to the key that service issued, and `REGLENS_LLM_MODEL=Qwen/Qwen3.8-27B-FP8` (or the exact served model ID if the host uses an alias).
3. Run `python ai_assist.py --ping`. It sends one small request and reports the served model or an error without printing the key.
4. Run `streamlit run app.py`, open a case, and choose **Ask AI or prepare a prompt**. Check the source citations and proposed wording before any expert decision. If the endpoint is unavailable, the manual prompt and paste-back path remain available.

No API call runs until you request a draft or ping. Changing the configured model or endpoint invalidates cached AI drafts; official article text is never edited.

## Who owns what

Each person commits only their own files. The shared formats and function signatures are in [CONTRACT.md](CONTRACT.md).

| Person | Files |
|---|---|
| P1 · Ingest | `ingest.py`, `run_pipeline.py`, `evaluate.py`, `requirements.txt` |
| P2 · Rules | `detect_rules.py` |
| P3 · Similarity | `detect_similarity.py` |
| P4 · App | `app.py` |
| P5 · AI | `ai_assist.py`, `prompts/` |

Test data: `data/mock_articles.json` and `data/mock_findings.json` (fictional, for testing only).

## Real data (Phase 2: CAR I + CAR IX)

Download from https://www.gcaa.gov.ae/en/epublication/civil-aviation-regulations/ into `data/raw/`, keeping the original file names:

| RegLens name | GCAA file | Folder |
|---|---|---|
| `CAR-DEF` | CAR-DEF – DEFINITIONS – ISSUE 02.pdf | CAR I - DEFINITIONS and BASIC REGULATION |
| `CAR-BR` | CAR-BR - ISSUE 02.pdf | CAR I - DEFINITIONS and BASIC REGULATION |
| `CAR-ADR` | CAR ADR- AERODROMES - ISSUE 11.pdf | CAR IX - AERODROMES REGULATIONS |
| `CAR-AGA-PART-ADR` | CAR-AGA - PART-ADR - ISSUE 02.pdf | CAR IX → CAR AGA - AERODROMES AND GROUND AIDS |

CAR-DEF is a glossary table; `ingest.py` turns each term into one article (`CAR-DEF|Apron (APN)`). Needs `pdfplumber`.

Optional: `data/regulations.csv` with columns `file,regulation` overrides the regulation name taken from each file name.
