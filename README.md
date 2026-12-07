# HDFC Mutual Fund Facts-Only RAG Chatbot

Class demo: a small retrieval-augmented FAQ over five HDFC scheme pages. Answers use only indexed public text, include one source link, and refuse investment advice.

**Disclaimer (shown in the UI):** Facts-only. No investment advice.

## What it does

- **Corpus:** One AMC (HDFC Mutual Fund), five direct-growth scheme pages listed in `data/sources.csv`.
- **RAG pipeline:** load → chunk → embed (`sentence-transformers/all-MiniLM-L6-v2`) → ChromaDB → retrieve → guardrails → extractive answer.
- **Constraints:** No return calculations, no PII storage, no third-party blogs as sources. Answers are ≤3 sentences plus `Last updated from sources: <date>`.

## Requirements

- Python **3.12+** (tested on 3.12)
- Network access for the first ingest (fetch Groww pages and download the embedding model)

### API keys (`.env`)

| Piece | Technology | Key in `.env` |
| --- | --- | --- |
| **Embeddings + retrieval** | Hugging Face `sentence-transformers/all-MiniLM-L6-v2` (local) | `HF_TOKEN` optional |
| **Optional answer LLM** | Groq | `GROQ_API_KEY` |

Retrieval (`python -m src.retriever`) only uses **MiniLM + Chroma**. It does not call Groq.

1. Copy `.env.example` to `.env`.
2. Add `GROQ_API_KEY=gsk_...` if you plan to use Groq later.
3. Leave `USE_LLM=false` for the class demo (extractive answers, no Groq calls yet).

`.env` is gitignored. Never commit real keys.

## Setup

From the project root (`Ragbot`):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

On macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Build the index

Fetches the five URLs in `data/sources.csv`, chunks them, and writes `data/chroma/`:

```powershell
python -m src.ingest
```

Expected output shape: `urls=5 chunks=<n> collection=<n>` (about 297 chunks as of a full ingest).

Re-run this command whenever you change sources or want fresher page text. It **replaces** the collection; it does not append forever.

## Run the UI

```powershell
python -m streamlit run src/app.py
```

Open the local URL Streamlit prints (default `http://localhost:8501`).

## Deploy on Render

Step-by-step instructions, env vars, and troubleshooting: **[`docs/deploy-render.md`](docs/deploy-render.md)**.

Quick summary:

1. Connect [build27sep](https://github.com/kratinmehrotra15-rgb/build27sep) on Render (Blueprint from `render.yaml` or manual Web Service).
2. Set **`GROQ_API_KEY`** (secret) in the Render dashboard; optional **`HF_TOKEN`**.
3. Use **Starter** plan (2 GB RAM) if the free tier OOMs when loading MiniLM.
4. Build runs **`python -m src.ingest`** so `data/chroma/` exists on the server (not in Git).

## Ask from the terminal

One question:

```powershell
python -m src.query "What is the expense ratio of HDFC Large Cap Fund Direct Growth?"
```

Interactive chat (type questions; uses **Groq** when `USE_LLM=true` and `GROQ_API_KEY` is set in `.env`):

```powershell
python -m src.query --chat
```

Flow: guardrails → Hugging Face retrieval (Chroma) → Groq answer from the top chunks only.

## Test retrieval only (top 4 chunks)

Does not run guardrails or format a final answer—only embeds the question and prints Chroma hits:

```powershell
python -m src.retriever "expense ratio of HDFC Large Cap"
python -m src.retriever "ELSS lock-in"
```

You need a built index first (`python -m src.ingest`). Lower **distance** means a closer vector match.

## Scope (AMC + schemes)

| Category | Scheme | Source page |
| --- | --- | --- |
| Large Cap | HDFC Large Cap Fund Direct Growth | https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth |
| Flexi Cap | HDFC Equity Fund Direct Growth | https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth |
| ELSS | HDFC ELSS Tax Saver Fund Direct Plan Growth | https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth |
| Small Cap | HDFC Small Cap Fund Direct Growth | https://groww.in/mutual-funds/hdfc-small-cap-fund-direct-growth |
| Balanced Advantage | HDFC Balanced Advantage Fund Direct Growth | https://groww.in/mutual-funds/hdfc-balanced-advantage-fund-direct-growth |

The submitted source list is `data/sources.csv` (and `data/sources.md` for the same URLs in table form).

## Project layout

```
data/sources.csv          # allow-listed URLs
data/chroma/              # vector index (generated; gitignored)
src/loader.py             # fetch + extract page text
src/chunker.py            # section-aware chunks
src/embedder.py           # MiniLM embeddings
src/store.py              # Chroma persistence
src/ingest.py             # rebuild index CLI
src/retriever.py          # top-4 search
src/guardrails.py         # PII, advice, performance
src/answerer.py           # extractive answers
src/query.py              # end-to-end query
src/app.py                # Streamlit UI
samples/qa.md             # sample questions and answers
docs/PRD.md               # product spec
docs/architecture.md      # technical design
docs/implementation.md    # phased build plan
```

## Known limits

- **Freshness:** Answers reflect the last successful `python -m src.ingest`. The `Last updated from sources:` line is the freshness signal.
- **Plans:** Indexed pages are **direct growth** plans on Groww. Regular or IDCW facts appear only if they are on those pages.
- **Statements:** The bot can repeat published steps about tax docs or statements. It cannot log in or download a user’s own file.
- **Source conflicts:** If a Groww page and an AMC SID/KIM disagree, the citation is the URL of the chunk that was retrieved.
- **Performance:** The demo does not compute or compare returns across schemes.
- **Out of corpus:** Questions about schemes or AMCs not in `data/sources.csv` may retrieve a weak match; prefer factual questions that name one of the five schemes.

## Sample Q&A

See [`samples/qa.md`](samples/qa.md) for ten real assistant runs (factual answers, advice refusal, performance refusal, and not-in-corpus).

## Demo checklist

1. `python -m src.ingest` and note the chunk count.
2. Expense-ratio example in the UI: ≤3 sentences, working Groww link.
3. ELSS lock-in example: matches indexed text (e.g. 3Y lock-in).
4. “Should I buy HDFC Small Cap?” → refusal, no recommendation.
5. “Which fund has higher returns?” → no return figure or ranking.
6. Message with a phone number → not echoed, not stored.