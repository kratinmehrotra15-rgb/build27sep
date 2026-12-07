# PRD — Mutual Fund Facts-Only RAG Chatbot (Class Demo)

| | |
| --- | --- |
| What this is | A class demo of a small RAG chatbot |
| Domain | HDFC Mutual Fund scheme FAQs, facts only |
| Pipeline | Load → Chunk → Embed → Store → Retrieve → Answer |
| Embedding | `sentence-transformers/all-MiniLM-L6-v2` |
| Vector DB | ChromaDB |
| Advice | None. Every answer cites one public source |

This document is the build spec for the demo. The chatbot answers published facts about five HDFC schemes. It does not recommend funds.

---

## 1. Why we are building it

The assignment is to show a full RAG loop on a narrow, checkable corpus.

Retail users and support teams ask the same mutual fund questions over and over: expense ratio, exit load, minimum SIP, ELSS lock-in, riskometer, benchmark, and how to download a capital-gains statement. Those facts live on public scheme pages. A generic chat answer often adds opinion, invents a number, or skips the source.

The demo assistant:

- Answers only from pages we indexed.
- Puts one source link on every answer.
- Refuses “should I buy / sell / which is better?”.
- Stays at three sentences or fewer and shows when the sources were last loaded.

## 2. Demo goal

A classmate or instructor can open the UI, ask a factual question, and see a short cited answer. They can also ask for advice and see a refusal. Behind that, the code runs every RAG stage as its own step, so the demo can walk the pipeline, not only the chat box.

**In scope for the demo**

- One AMC: HDFC Mutual Fund.
- Five public scheme pages (below).
- Factual Q&A with one citation.
- A tiny UI: welcome line, three example questions, and the note “Facts-only. No investment advice.”

**Out of scope**

- Investment advice, portfolio allocation, or “which fund should I pick?”.
- Computing or comparing returns.
- Other AMCs, stocks, or tax filing.
- User accounts, live transactions, or downloading someone’s real statement.
- PII: PAN, Aadhaar, account numbers, OTPs, emails, phone numbers. Do not accept or store them.
- Screenshots of any app back-end, or third-party blogs, as sources.

## 3. Who it is for

| Audience | What they use it for |
| --- | --- |
| Class demo | See ingestion and retrieval work on real public pages. |
| Retail user (simulated) | Look up one scheme fact and open the source. |
| Support / content team (simulated) | Reuse a short, cited answer to a repetitive question. |

## 4. Corpus

Seed the index from these five Groww pages. They are public scheme pages for HDFC direct-growth plans.

| Category | URL |
| --- | --- |
| Large Cap | https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth |
| Flexi Cap | https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth |
| ELSS | https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth |
| Small Cap | https://groww.in/mutual-funds/hdfc-small-cap-fund-direct-growth |
| Balanced Advantage (Hybrid) | https://groww.in/mutual-funds/hdfc-balanced-advantage-fund-direct-growth |

Allowed page types, if a seed page points at them and we actually fetch them: AMC / SEBI / AMFI factsheets, KIM or SID, scheme FAQs, fee and charges pages, riskometer and benchmark notes, statement and tax-doc guides.

The submitted source list is the URLs we really used (CSV or Markdown), not a wishlist.

### Questions the bot should answer

| Fact | Example |
| --- | --- |
| Expense ratio | “Expense ratio of HDFC Large Cap Fund?” |
| Exit load | “Exit load on HDFC Equity Fund?” |
| Minimum SIP | “Minimum SIP for HDFC Small Cap?” |
| Lock-in | “What is the ELSS lock-in?” |
| Riskometer | “Riskometer of HDFC Balanced Advantage?” |
| Benchmark | “Benchmark of HDFC Large Cap?” |
| Statements | “How do I download a capital-gains statement?” |

If someone asks for returns or “which performed better,” do not calculate anything. Link the official factsheet.

## 5. What the user sees

One screen.

1. **Welcome line** naming the assistant and the five HDFC schemes.
2. **Disclaimer, always visible:** `Facts-only. No investment advice.`
3. **Three example questions** the user can click, for example:
   - What is the expense ratio of HDFC Large Cap Fund Direct Growth?
   - What is the lock-in period of HDFC ELSS Tax Saver Fund?
   - What is the minimum SIP for HDFC Small Cap Fund?
4. A text box and the answer.

**Factual answer**

- At most 3 sentences.
- Exactly one citation link (a URL from the source list).
- Line: `Last updated from sources: YYYY-MM-DD` (the ingest date, not a date the model makes up).

**Advice refusal** (“Should I buy this?”, “Which fund is best for me?”, allocation questions)

- Polite, 1–3 sentences.
- Says the assistant only repeats published facts and does not give investment advice.
- One relevant educational link (SEBI or AMFI investor education, or the named scheme page).
- Same last-updated line.

**PII.** If the message contains PAN, Aadhaar, an account number, an OTP, an email, or a phone number, do not store it, do not echo it, and do not embed it. Ask for a general question with those details removed.

**Not in the index.** Say the fact was not found in the indexed sources. Still show one relevant link if a scheme was named. Do not invent expense ratios, loads, or SIP amounts.

## 6. Requirements

| ID | Requirement |
| --- | --- |
| FR-1 | Load the five scheme pages into a local corpus, with URL, scheme name, category, and fetch date. |
| FR-2 | Chunk, embed, and store vectors in ChromaDB before answering. |
| FR-3 | Answer a factual question only from retrieved chunks. |
| FR-4 | If the chunks do not contain the fact, say so. Do not fill the gap from model memory. |
| FR-5 | Every answer, including refusals, includes exactly one citation URL from the source list. |
| FR-6 | Refuse opinion and portfolio questions. Do not rank schemes. |
| FR-7 | Do not compute or compare returns. Point performance questions at the factsheet. |
| FR-8 | Do not accept or store PII. |
| FR-9 | UI shows the welcome line, three examples, and “Facts-only. No investment advice.” |
| FR-10 | A documented command rebuilds the Chroma collection from the source list. |

## 7. RAG pipeline (what the demo walks through)

Ingestion and retrieval are separate. The chat path only reads the index; it does not scrape on each question.

```
5 public pages
  → 1. Load
  → 2. Chunk
  → 3. Embed (all-MiniLM-L6-v2)
  → 4. Store in ChromaDB
  → 5. Retrieve top-k for the question
  → 6. Guardrails (advice, PII, performance, missing fact)
  → 7. Answer + one link + last-updated date
```

### 7.1 Load

- HTTP fetch of each source URL.
- Keep scheme facts (fees, exit load, SIP minimum, lock-in, riskometer, benchmark, statement steps). Drop nav, ads, and “funds you may like.”
- Save metadata: `source_url`, `scheme_name`, `category`, `fetched_at`.
- If one URL fails, stop that page. Do not replace it with a blog or a different scheme.

### 7.2 Chunk

These pages are short fact sheets (label + value), not essays. A chunk that splits “Exit load” from “1% if redeemed within 1 year” makes retrieval useless. A chunk that glues two schemes together makes the citation wrong.

**Strategy: section-aware chunks, small overlap.**

| Rule | Decision |
| --- | --- |
| Split on | Headings and labeled blocks: Expense ratio, Exit load, Minimum SIP, Lock-in, Riskometer, Benchmark, and statement / tax-doc notes |
| Target size | 400–600 characters |
| Hard cap | 800 characters |
| Overlap | 50–80 characters, only when a section is longer than the cap |
| Do not split | A single label-value row |
| On each chunk | `source_url`, `scheme_name`, `category`, `section`, `fetched_at` |
| Fallback | If a page has no headings, use paragraph chunks of the same size and still attach the page URL |

Why this size: `all-MiniLM-L6-v2` works best on short text, and each user question asks for one fact. Keeping one fact plus its scheme name in the chunk is more important than stuffing a whole page into one vector.

### 7.3 Embed

- Model: `sentence-transformers/all-MiniLM-L6-v2` (local, 384 dimensions).
- Embed chunk text only. The URL stays in metadata so the citation is copied, not generated.
- Use the same model at index time and at query time. One Chroma collection, one model.

### 7.4 Store

- ChromaDB on local disk. Collection name: `hdfc_mf_faq`.
- A rebuild deletes and recreates the collection so old chunks do not linger.
- Path and rebuild command go in the README.

### 7.5 Retrieve

- Embed the user question with MiniLM.
- Fetch top 4 chunks.
- If the question names a scheme, prefer chunks with that `scheme_name`.
- Pass those chunks to the answer step. Do not answer from the rest of the collection.

### 7.6 Answer and guardrails

| Situation | What the demo should do |
| --- | --- |
| Fact is in the chunks | ≤3 sentences, one `source_url` from the chunk that contains the fact, plus the last-updated line |
| Advice or “which is better” | Refusal + one educational link. No ranking |
| Returns or performance comparison | No numbers, no winner. Link the factsheet |
| PII in the message | Drop the message. Ask them to rephrase. Nothing is written to Chroma or a chat log |
| Other AMC, or empty retrieval | “Not found in the indexed sources.” One relevant scheme link if they named a scheme we cover |

## 8. What we will submit

| Item | Done when |
| --- | --- |
| Prototype | Local app or notebook that runs load → answer. If it cannot be hosted, a demo video of 3 minutes or less |
| Source list | CSV or Markdown of the URLs used |
| README | Setup, AMC + five schemes, how to rebuild the index, known limits |
| Sample Q&A | 5–10 questions with the assistant’s answers and links |
| Disclaimer | UI text: “Facts-only. No investment advice.” |

## 9. Limits to state in the README

- Answers are only as new as the last ingest. The date line is the freshness check.
- Pages are direct-growth plans. Regular or IDCW facts are included only when they appear on those pages.
- The bot can describe how to download a statement. It cannot log in or fetch a person’s file.
- If a Groww page and an AMC SID/KIM disagree, cite the page the chunk came from.
- The demo does not compare performance across the five schemes.

## 10. Demo checklist

1. Rebuild the index and show chunk count in Chroma.
2. Ask an expense-ratio question. Answer is ≤3 sentences and the link opens the scheme page.
3. Ask the ELSS lock-in question. The number matches the indexed page.
4. Ask “Should I buy HDFC Small Cap?” Refusal, no recommendation, one educational link.
5. Ask which fund has higher returns. No return figure and no ranking.
6. Paste a fake phone number. It is not repeated back and not stored.

## 11. Build order

1. Source list and loader.
2. Chunker, then print a few chunks to confirm a fact stays with its label.
3. Embed with MiniLM and write ChromaDB.
4. Retriever and answer formatter (citation + date).
5. Guardrails: advice, performance, PII, missing fact.
6. Small UI.
7. Sample Q&A file and README.
