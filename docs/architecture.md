# Architecture — HDFC Mutual Fund Facts-Only RAG Chatbot

Class demo. This follows `docs/PRD.md`.

The app has two paths that do not share a request:

- **Ingest** runs offline. It loads public pages, chunks them, embeds them, and writes ChromaDB.
- **Query** runs when someone types in the UI. It never scrapes. It reads the index, applies guardrails, and returns a short cited answer.

```
INGEST (once, or on rebuild)
  sources.csv → Load → Chunk → Embed → ChromaDB (hdfc_mf_faq)

QUERY (each question)
  UI → PII / advice guardrails
     → Embed question → Retrieve top 4
     → Performance / empty-hit guardrails
     → Answer (≤3 sentences + one URL + last-updated date)
```

Stack: Python, `sentence-transformers/all-MiniLM-L6-v2`, ChromaDB, a one-page Streamlit UI. No user database. No chat log.

---

## 1. Components

| Module | Role | Reads | Writes |
| --- | --- | --- | --- |
| `sources.csv` | The corpus. One row per URL we actually index. | — | Hand-edited, then submitted as the source list |
| `loader` | Fetch a URL and extract visible scheme text. | HTTP page | In-memory document |
| `chunker` | Split one document into section-sized chunks. | Document | Chunks + metadata |
| `embedder` | MiniLM, shared by ingest and query. | Text | 384-d vector |
| `store` | Chroma collection `hdfc_mf_faq` on local disk. | Vectors + metadata | `data/chroma/` |
| `guardrails` | Block PII, advice, and performance math before an answer is phrased. | User text, optional hits | Allow, or a fixed refusal |
| `retriever` | Embed the question, filter by scheme when named, return top 4. | Chroma | Hits |
| `answerer` | Phrase at most 3 sentences from the chosen hit. Citation is copied from metadata. | Hits | Answer text |
| `ui` | Welcome line, disclaimer, 3 example questions, input, answer. | User | Calls the query path |

Suggested layout:

```
Ragbot/
  docs/
    PRD.md
    architecture.md
    problemstatement.txt
  data/
    sources.csv
    chroma/                 # gitignored
  src/
    ingest.py               # CLI: python -m src.ingest
    loader.py
    chunker.py
    embedder.py
    store.py
    guardrails.py
    retriever.py
    answerer.py
    app.py                  # streamlit run src/app.py
  samples/
    qa.md                   # 5–10 demo Q&A pairs
  README.md
```

`ingest.py` is the only writer of `data/chroma/`. `app.py` only opens the collection for search.

---

## 2. Corpus contract

`data/sources.csv` is the allow-list. The loader refuses any URL that is not in this file.

| column | example |
| --- | --- |
| `category` | Large Cap |
| `scheme_name` | HDFC Large Cap Fund Direct Growth |
| `url` | https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth |
| `source_type` | scheme_page |

Seed rows are the five Groww URLs in the PRD. An official AMC, SEBI, or AMFI page (factsheet, KIM/SID, fee page, riskometer note, statement guide) may be added as another row. Blogs and back-end screenshots are not valid rows.

A fixed educational URL (SEBI or AMFI investor-education page) lives in config, not in the vector index. Refusals cite that URL, or the named scheme’s `url` from this CSV when the question names a scheme we cover.

---

## 3. Ingest path

```
sources.csv
    │
    ▼
loader ── one document per URL
    │       { text, source_url, scheme_name, category, fetched_at }
    ▼
chunker ── many chunks, one scheme each
    │
    ▼
embedder ── MiniLM, text only
    │
    ▼
store.replace_collection()
```

### 3.1 Load

For each CSV row:

1. GET the URL.
2. Extract main text. Drop navigation, ads, and recommendation blocks (“funds you may like”).
3. Attach `source_url`, `scheme_name`, `category`, `fetched_at` (UTC date, `YYYY-MM-DD`).

If a fetch or parse fails, ingest stops with that URL in the error. It does not substitute another page. A rebuild that fails leaves the previous Chroma directory untouched until the new collection is ready to swap in.

### 3.2 Chunk

Pages are label/value fact sheets. The chunker splits on headings and labeled blocks (expense ratio, exit load, minimum SIP, lock-in, riskometer, benchmark, statement / tax-doc notes).

| Rule | Value |
| --- | --- |
| Target | 400–600 characters |
| Hard cap | 800 characters |
| Overlap | 50–80 characters, only after a section exceeds the cap |
| Atomic unit | One label-value row is never split |
| Fallback | No headings → paragraph windows of the same size, same metadata |

Each chunk:

```
{
  "id": "<scheme-slug>-<section>-<n>",
  "text": "HDFC ELSS Tax Saver Fund Direct Plan Growth\nLock-in: 3 years",
  "metadata": {
    "source_url": "https://...",
    "scheme_name": "HDFC ELSS Tax Saver Fund Direct Plan Growth",
    "category": "ELSS",
    "section": "lock-in",
    "fetched_at": "2026-09-27"
  }
}
```

The scheme name is prefixed onto `text` so a short value (“3 years”) still embeds next to the fund it belongs to. The citation URL is not part of the embedded string. It is copied from `metadata.source_url` later.

### 3.3 Embed and store

- Model: `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions). Loaded once per process.
- Collection: `hdfc_mf_faq`.
- Persist directory: `data/chroma/`.
- Distance: cosine.
- Rebuild: write a new collection, then replace the old one. Old chunks from a removed URL must not remain.
- IDs are deterministic from scheme + section + index so a rebuild overwrites cleanly.

Chroma stores the vector, the chunk text, and the metadata fields above. Nothing from a user question is written here.

---

## 4. Query path

```
user text
    │
    ├─ PII? ──────────────► refusal, stop (no embed, no log)
    ├─ advice? ───────────► refusal + educational or scheme URL, stop
    │
    ▼
embed question (same MiniLM)
    │
    ▼
retrieve top 4
    │   filter metadata.scheme_name when the question names one in-scope scheme
    │
    ├─ performance? ──────► factsheet link from the best hit, no return figures
    ├─ no usable hit? ────► "Not found in the indexed sources." + scheme URL if named
    │
    ▼
answer from the chosen chunk only
    ≤3 sentences
    one source_url
    Last updated from sources: <metadata.fetched_at>
```

Guardrails run on the raw question first so PAN, phone numbers, and “should I buy?” never become a vector and never reach the answerer.

### 4.1 Retrieve

1. Embed the question with the same MiniLM instance used at ingest.
2. If a scheme name or category from `sources.csv` appears in the question, filter to that `scheme_name`. If the filter returns nothing, run the unfiltered query once and still prefer hits for the named scheme.
3. `k = 4`.
4. The answerer may use only these hits.

### 4.2 Answer

The answerer does not browse and does not use numbers that are absent from the chosen chunk.

For this demo the answer is **extractive**:

- Pick the highest-ranked hit whose text contains the asked fact (expense ratio, exit load, SIP, lock-in, riskometer, benchmark, or statement steps).
- Render at most three sentences by trimming that chunk, not by asking a model to recall the fund.
- Set the citation to that hit’s `source_url`.
- Set the date line to that hit’s `fetched_at`.

An LLM call is optional and off by default. If one is added later, it may see only the four hit texts, it must not change the citation URL, and a missing fact still returns the not-found template. The demo does not depend on an API key.

### 4.3 Guardrail responses

All of these still include exactly one URL and the last-updated line (corpus ingest date when no chunk was used).

| Check | Detection | Response |
| --- | --- | --- |
| PII | PAN, Aadhaar, account-number, OTP, email, or phone patterns | Ask for a general question with personal details removed. Do not echo the match. |
| Advice | buy / sell / hold / “should I” / “which is better” / allocation | Facts only, no advice. Link: named scheme URL, otherwise the SEBI/AMFI education URL. |
| Performance | returns, CAGR, “performed better”, ranking funds | Do not compute. Link the factsheet URL on the best in-scope hit. |
| Out of corpus | Another AMC, or no hit that states the fact | “Not found in the indexed sources.” If they named one of the five schemes, cite that scheme URL. |

---

## 5. UI

One Streamlit page. It calls the query function and renders the string it returns.

- Welcome line: facts-only assistant for the five HDFC schemes.
- Static note: `Facts-only. No investment advice.`
- Three buttons that submit the PRD example questions (expense ratio, ELSS lock-in, minimum SIP).
- Text input and the answer, with the citation as a real hyperlink.

The page does not keep a transcript on disk. Widget state for the current session is enough for the demo.

---

## 6. What is stored

| Data | Where | Lifetime |
| --- | --- | --- |
| Source list | `data/sources.csv` | In the repo |
| Page text and chunk metadata | Chroma `hdfc_mf_faq` | Until the next rebuild |
| Vectors | Same collection | Until the next rebuild |
| User questions | Memory of the Streamlit session | Tab close |
| PII | Nowhere | — |

---

## 7. Failure behavior

| Failure | What the demo does |
| --- | --- |
| One source URL fails during ingest | Stop and name the URL. Do not index a substitute. |
| Chroma directory missing at query time | UI asks to run ingest. It does not fetch pages itself. |
| Embedder model not downloaded yet | First ingest downloads `all-MiniLM-L6-v2`. Query uses that local copy afterward. |
| Retrieved chunks do not contain the asked number | Not-found answer. No guessed expense ratio or exit load. |
| Groww text and an AMC SID disagree | Cite the URL on the chunk that was retrieved. The README states this limit. |

---

## 8. How this maps to the PRD

| PRD | Architecture |
| --- | --- |
| FR-1 Load five pages with metadata | `loader` + `sources.csv` |
| FR-2 Chunk, embed, store before answering | `ingest.py` only |
| FR-3, FR-4 Answer only from hits; say when the fact is missing | `retriever` + extractive `answerer` |
| FR-5 One citation from the source list | `metadata.source_url` copied onto the answer |
| FR-6, FR-7, FR-8 Advice, performance, PII | `guardrails` before the answerer |
| FR-9 Tiny UI | `app.py` |
| FR-10 Rebuild command | `python -m src.ingest` replaces `hdfc_mf_faq` |

Demo walk-through stays the PRD checklist: rebuild and show the chunk count, one factual answer, one advice refusal, one performance refusal, one PII refusal.
