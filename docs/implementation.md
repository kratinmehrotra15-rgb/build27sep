# Implementation plan — phase by phase

Use this with `docs/architecture.md` and `docs/PRD.md`.

Do one phase per Cursor chat. Paste that phase’s prompt at the bottom of the section. Do not start the next phase until the “Done when” checks pass.

Rules for every phase:

- Follow `docs/architecture.md`. Do not add an LLM, a user database, or a chat log.
- Query code must not fetch web pages. Only ingest fetches URLs.
- Citation URLs are copied from metadata or `data/sources.csv`. They are never invented.
- Stay inside the files listed for that phase.

| Phase | What it builds | RAG stage |
| --- | --- | --- |
| 0 | Project skeleton | — |
| 1 | `sources.csv` + loader | Load |
| 2 | Chunker | Chunk |
| 3 | Embedder, Chroma store, ingest CLI | Embed + store |
| 4 | Retriever | Retrieve |
| 5 | Guardrails | Guardrails |
| 6 | Extractive answerer + query function | Answer |
| 7 | Streamlit UI | Demo screen |
| 8 | Sample Q&A + README | Submission |

---

## Phase 0 — Skeleton

**Goal.** Empty packages, dependencies, and ignore rules so later phases have a place to land.

**Create**

- `requirements.txt` with pinned-enough packages: `beautifulsoup4`, `lxml`, `requests`, `sentence-transformers`, `chromadb`, `streamlit`.
- `src/__init__.py`
- `src/config.py` with:
  - `SOURCES_CSV = data/sources.csv`
  - `CHROMA_DIR = data/chroma`
  - `COLLECTION_NAME = hdfc_mf_faq`
  - `EMBEDDING_MODEL = sentence-transformers/all-MiniLM-L6-v2`
  - `TOP_K = 4`
  - `EDUCATION_URL` = an AMFI or SEBI investor-education page (constant, not indexed)
- `.gitignore` entries for `data/chroma/`, `__pycache__/`, `.venv/`, `*.pyc`
- `data/.gitkeep`

**Do not** fetch pages, embed, or build the UI.

**Done when**

- `python -c "import src.config"` works from the repo root after `pip install -r requirements.txt`.

**Prompt**

```
Implement Phase 0 only from docs/implementation.md. Follow docs/architecture.md.
Create the Python skeleton, requirements.txt, src/config.py, and .gitignore.
Do not fetch pages, add Chroma code, or build the UI.
```

---

## Phase 1 — Source list and loader

**Goal.** The allow-list of five HDFC scheme pages, and a loader that turns one row into a document.

**Create**

- `data/sources.csv` with columns `category,scheme_name,url,source_type`.
- Five rows, `source_type` = `scheme_page`:

| category | scheme_name | url |
| --- | --- | --- |
| Large Cap | HDFC Large Cap Fund Direct Growth | https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth |
| Flexi Cap | HDFC Equity Fund Direct Growth | https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth |
| ELSS | HDFC ELSS Tax Saver Fund Direct Plan Growth | https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth |
| Small Cap | HDFC Small Cap Fund Direct Growth | https://groww.in/mutual-funds/hdfc-small-cap-fund-direct-growth |
| Balanced Advantage | HDFC Balanced Advantage Fund Direct Growth | https://groww.in/mutual-funds/hdfc-balanced-advantage-fund-direct-growth |

- `src/loader.py`
  - `load_sources()` reads the CSV and returns rows. Reject a row with a missing URL.
  - `fetch_document(row)` GETs `row["url"]` only. Extract main visible text with BeautifulSoup. Remove `script`, `style`, `nav`, `footer`, and blocks whose text is recommendation chrome (“you may like”, “compare”, “more funds”).
  - Return `{ "text", "source_url", "scheme_name", "category", "fetched_at" }`. `fetched_at` is today’s UTC date `YYYY-MM-DD`.
  - On HTTP or empty-body failure, raise an error that includes the URL. Do not try a different URL.
  - `load_corpus()` loads every row. If one fetch fails, stop and do not return a partial corpus.

**Do not** chunk, embed, or write Chroma.

**Done when**

- A short script or `python -c` prints scheme name, fetch date, and text length for all five URLs.
- Text contains scheme facts (expense ratio, exit load, or SIP), not only the site header.
- A bad URL raises and names that URL.

**Prompt**

```
Implement Phase 1 only from docs/implementation.md. Follow docs/architecture.md sections 2 and 3.1.
Add data/sources.csv with the five HDFC Groww URLs and src/loader.py.
The loader may fetch only URLs listed in the CSV. If one fetch fails, stop and name that URL.
Do not chunk, embed, or write ChromaDB.
```

---

## Phase 2 — Chunker

**Goal.** Section-aware chunks so one fact stays with its label and its scheme.

**Create** `src/chunker.py`

- `chunk_document(doc) -> list[dict]`
- Split on headings and labeled blocks: expense ratio, exit load, minimum SIP, lock-in, riskometer, benchmark, statement / tax / capital gains.
- Target 400–600 characters. Hard cap 800. Overlap 50–80 characters only when a section is longer than the cap.
- Never split a single `label: value` row.
- If the page has no usable headings, fall back to paragraph windows with the same size cap. Still attach the page URL.
- Prefix every chunk `text` with `scheme_name` and a newline. Do not put the URL inside `text`.
- Chunk shape:

```
{
  "id": "<scheme-slug>-<section>-<n>",
  "text": "<scheme_name>\n...",
  "metadata": {
    "source_url": "...",
    "scheme_name": "...",
    "category": "...",
    "section": "...",
    "fetched_at": "YYYY-MM-DD"
  }
}
```

- IDs are stable: slug of `scheme_name`, section slug, and index starting at 0.
- `chunk_corpus(docs)` concatenates chunks from each document. One chunk belongs to one scheme.

**Do not** call the embedding model or open Chroma.

**Done when**

- Running the chunker on the loaded corpus prints, for a few chunks: id, section, character length, and the first line (the scheme name).
- No chunk is longer than 800 characters.
- A spot-check shows “Exit load” (or the page’s equivalent label) in the same chunk as its value.
- Two different schemes never share a chunk id prefix.

**Prompt**

```
Implement Phase 2 only from docs/implementation.md. Follow docs/architecture.md section 3.2.
Add src/chunker.py. Use the Phase 1 loader as input.
Section-aware chunks, 400–600 characters, hard cap 800, overlap only past the cap, scheme name prefixed on text, URL only in metadata.
Do not embed and do not write ChromaDB. Print a few chunks so I can check that a label and its value stay together.
```

---

## Phase 3 — Embed, store, ingest

**Goal.** One command rebuilds the vector index. This is the first time the model and Chroma are used.

**Create**

- `src/embedder.py`
  - Load `sentence-transformers/all-MiniLM-L6-v2` once per process.
  - `embed_texts(texts: list[str]) -> list[list[float]]` using that model.
  - Embed chunk `text` only.
- `src/store.py`
  - Persistent client at `data/chroma`.
  - Collection `hdfc_mf_faq`, cosine space.
  - `replace_collection(chunks, embeddings)` writes a new collection, then swaps it in so a failed rebuild does not wipe a good index first. After success, chunks from URLs no longer in the CSV are gone.
  - Store ids, documents (chunk text), embeddings, and metadata (`source_url`, `scheme_name`, `category`, `section`, `fetched_at`).
  - `get_collection()` opens the existing collection for search. It does not create an empty one silently.
  - `count()` returns the number of stored chunks.
- `src/ingest.py`
  - `python -m src.ingest` runs load → chunk → embed → `replace_collection`.
  - Prints URL count, chunk count, and collection count.
  - If any URL fails, print the URL and exit non-zero. Do not leave a half-written new collection as the live one.

**Do not** add the retriever, guardrails, or UI.

**Done when**

- `python -m src.ingest` finishes and prints a chunk count greater than 0.
- Running it twice ends with a similar count (rebuild replaces; it does not append forever).
- A Chroma peek shows metadata fields and does not show user questions.

**Prompt**

```
Implement Phase 3 only from docs/implementation.md. Follow docs/architecture.md section 3.3.
Add src/embedder.py, src/store.py, and src/ingest.py.
Model: sentence-transformers/all-MiniLM-L6-v2. Collection: hdfc_mf_faq at data/chroma, cosine.
python -m src.ingest rebuilds the collection. A failed URL must not destroy the previous good index.
Do not add retrieval, guardrails, or the Streamlit UI.
```

---

## Phase 4 — Retriever

**Goal.** Turn a question into the top 4 chunks. Read-only.

**Create** `src/retriever.py`

- `retrieve(question: str) -> list[hit]`
- Embed the question with the Phase 3 embedder (same model).
- `k = 4`.
- If the question mentions a `scheme_name` or `category` from `sources.csv`, filter on `scheme_name`. If that filter returns no hits, query again without the filter and still sort in-scope scheme hits first.
- Each hit includes `text`, `metadata`, and distance or score.
- Do not write to Chroma. If the collection is missing, raise a clear “run python -m src.ingest” error.

**Do not** phrase the user-facing answer yet. Do not add PII or advice checks (Phase 5).

**Done when**

- “expense ratio of HDFC Large Cap” returns hits whose `scheme_name` is the large-cap fund and whose text mentions expense ratio.
- “ELSS lock-in” returns the ELSS scheme.
- A question asked before ingest raises the ingest hint instead of fetching the web.

**Prompt**

```
Implement Phase 4 only from docs/implementation.md. Follow docs/architecture.md section 4.1.
Add src/retriever.py. Embed the question with the existing MiniLM embedder, search hdfc_mf_faq, top 4.
Filter by scheme_name when the question names a scheme from data/sources.csv.
Read-only. If Chroma is missing, tell the user to run python -m src.ingest. Do not add guardrails or the UI.
```

---

## Phase 5 — Guardrails

**Goal.** Stop unsafe questions before they are embedded or answered. Pure functions, no Chroma writes.

**Create** `src/guardrails.py`

Classify the raw question in this order:

1. **PII.** Match PAN, Aadhaar, email, phone, OTP, or a long account-number pattern. Return a refusal that does not echo the matched text. Tell the user to rephrase with personal details removed. No URL of the user’s data. Citation for this refusal is `EDUCATION_URL` only so we still show one public link. Include `Last updated from sources:` using the latest `fetched_at` in the index if the collection exists, otherwise omit the date rather than inventing one. Do not embed the question.
2. **Advice.** buy, sell, hold, “should I”, “which is better”, “best fund”, allocation, portfolio. Refusal of 1–3 sentences: facts only, no investment advice. Link the named scheme’s URL from `sources.csv` when they named one of the five; otherwise `EDUCATION_URL`.
3. **Performance.** returns, CAGR, “performed”, “which fund did better”, ranking. Mark the question so Phase 6 will not compute numbers. Do not answer it in this phase beyond a flag `kind = "performance"`.
4. Otherwise `kind = "factual"`.

Return a small result object, for example `{ "kind": "pii"|"advice"|"performance"|"factual", "answer": str | None, "citation_url": str | None }`. `answer` is set only for PII and advice, which stop the pipeline.

**Do not** change the retriever to call guardrails yet. Phase 6 wires the order.

**Done when**

- “Should I buy HDFC Small Cap?” is `advice`, cites that scheme’s CSV URL, and does not recommend it.
- “Which has higher returns?” is `performance`.
- A question containing a phone number or a PAN-like token is `pii`, and the answer string does not contain that token.
- “What is the exit load of HDFC Equity Fund?” is `factual`.

**Prompt**

```
Implement Phase 5 only from docs/implementation.md. Follow docs/architecture.md section 4.3.
Add src/guardrails.py with PII, advice, and performance checks.
PII and advice return a refusal and must not require an embedding call.
Do not echo PII. Do not wire this into the UI yet. Do not compute returns.
```

---

## Phase 6 — Answerer and query function

**Goal.** One function the UI can call: question in, cited answer out.

**Create**

- `src/answerer.py`
  - Extractive. No LLM.
  - From the top 4 hits, pick the best hit whose text actually contains the asked fact (expense ratio, exit load, minimum SIP, lock-in, riskometer, benchmark, or statement / capital-gains wording).
  - If none of the hits contain that fact, return the not-found answer: “Not found in the indexed sources.” If the question named one of the five schemes, cite that scheme URL from the CSV. Do not invent a number.
  - Otherwise trim the chosen chunk to at most 3 sentences. Do not add figures that are not in the chunk.
  - Append a blank line, the citation as the raw URL (the UI will link it), and `Last updated from sources: <metadata.fetched_at>`.
- `src/query.py`
  - Order is fixed:
    1. Guardrails on the raw text.
    2. If kind is `pii` or `advice`, return that refusal. Do not call `retrieve`.
    3. `retrieve`.
    4. If kind is `performance`, answer in ≤3 sentences that this assistant does not calculate or compare returns, and cite the best hit’s `source_url` (the factsheet / scheme page). No return percentage.
    5. Else call the answerer.
  - If Chroma is missing, return the “run python -m src.ingest” message. Do not fetch URLs.

**Do not** build Streamlit yet.

**Done when** a tiny CLI (`python -m src.query "..." ` or a `__main__` block) shows:

- An expense-ratio question: ≤3 sentences, one Groww URL, a last-updated line, and a number that appears in the retrieved chunk.
- “Should I buy HDFC Small Cap?”: refusal, scheme URL, no recommendation. Retriever is not required for this path.
- “Which of these has higher returns?”: no computed ranking and no made-up return.
- A phone number in the question: not present in the printed answer.

**Prompt**

```
Implement Phase 6 only from docs/implementation.md. Follow docs/architecture.md sections 4 and 4.2.
Add src/answerer.py and src/query.py.
Extractive answers only, no LLM. At most 3 sentences. Citation copied from hit metadata or sources.csv.
Pipeline order: PII and advice refusals happen before retrieve. Performance questions link the factsheet and do not compute returns.
Missing facts say "Not found in the indexed sources." Add a small CLI so I can test one question.
Do not build the Streamlit UI.
```

---

## Phase 7 — UI

**Goal.** The class-demo screen.

**Create** `src/app.py` as a Streamlit page.

- Welcome line naming the facts-only HDFC assistant and the five schemes.
- Always-visible note: `Facts-only. No investment advice.`
- Three buttons that send:
  1. What is the expense ratio of HDFC Large Cap Fund Direct Growth?
  2. What is the lock-in period of HDFC ELSS Tax Saver Fund?
  3. What is the minimum SIP for HDFC Small Cap Fund?
- A text box and a submit control.
- Call `query.answer(question)` and render the result. Make the citation URL a hyperlink.
- Do not write the question or the answer to disk. Do not call the loader.
- If the index is missing, show the ingest command. Do not start ingest from the page.

**Run:** `streamlit run src/app.py`

**Done when**

- The disclaimer and three examples are visible on first load.
- Clicking an example fills and answers.
- An advice question shows the refusal.
- Refreshing or reading the repo shows no new chat log file.

**Prompt**

```
Implement Phase 7 only from docs/implementation.md. Follow docs/architecture.md section 5.
Add src/app.py, a one-page Streamlit UI: welcome line, "Facts-only. No investment advice.", three example questions, text input, and the answer from src/query.py with the citation as a link.
Do not scrape on each question. Do not persist chat. Do not add an LLM.
```

---

## Phase 8 — Sample Q&A and README

**Goal.** The submission write-up. No new retrieval behavior unless a Phase 6 bug shows up while collecting answers.

**Create**

- `samples/qa.md` with 5–10 real runs from `src.query`. Mix:
  - at least one expense ratio, exit load, minimum SIP, ELSS lock-in, riskometer or benchmark, and statement question
  - one advice refusal
  - one performance refusal
  - one not-found or out-of-scope question
  - Each entry: question, full assistant answer, link.
- `README.md` with:
  - what the demo is (HDFC, five schemes, facts only)
  - setup: Python version, venv, `pip install -r requirements.txt`
  - `python -m src.ingest` then `streamlit run src/app.py`
  - scope table copied from the five CSV rows
  - known limits from PRD section 9 (freshness, direct-growth only, no live statement download, cite the chunk’s URL if sources disagree, no performance comparison)
  - the disclaimer string

**Do not** add features.

**Done when** another person can follow the README from a clean venv, ingest, open the UI, and match a sample answer’s citation to a URL in `data/sources.csv`.

**Prompt**

```
Implement Phase 8 only from docs/implementation.md.
Run the existing query CLI for 5–10 questions and write samples/qa.md with the real answers and links.
Write README.md with setup, python -m src.ingest, streamlit run src/app.py, the five-scheme scope, known limits from docs/PRD.md section 9, and the disclaimer "Facts-only. No investment advice."
Do not change the RAG pipeline unless a sample answer is missing its citation or contains a made-up number.
```

---

## After all phases

Demo order from the PRD:

1. `python -m src.ingest` and show the chunk count.
2. Expense-ratio question in the UI. Link opens the scheme page.
3. ELSS lock-in. The figure matches the indexed page.
4. “Should I buy HDFC Small Cap?” Refusal, no pick.
5. “Which fund has higher returns?” No return math.
6. A fake phone number is not repeated.
