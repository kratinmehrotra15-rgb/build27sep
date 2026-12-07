# Deploy on Render

Host the Streamlit app as a **Web Service**. The vector index is built during **deploy** (`python -m src.ingest`); it is not stored in Git.

Repo: [kratinmehrotra15-rgb/build27sep](https://github.com/kratinmehrotra15-rgb/build27sep)

---

## Prerequisites

1. [Render](https://render.com) account (free tier works for trials; see **RAM** below).
2. GitHub repo connected to Render (this project).
3. **Groq API key** — [console.groq.com/keys](https://console.groq.com/keys) (optional `HF_TOKEN` for faster model download).

---

## Option A — Blueprint (`render.yaml`) — recommended

1. In Render: **New** → **Blueprint**.
2. Connect **build27sep** and apply the blueprint from the repo root.
3. Open the new service → **Environment**:
   - `GROQ_API_KEY` = your `gsk_...` secret
   - `HF_TOKEN` = optional Hugging Face token
   - Confirm `USE_LLM=true`, `GROQ_MODEL=openai/gpt-oss-20b`
4. **Deploy**. First build often takes **8–15 minutes** (pip, MiniLM download, fetch 5 Groww pages, embed ~300 chunks).

Your app URL will look like: `https://hdfc-mf-rag.onrender.com`

---

## Option B — Manual Web Service

| Setting | Value |
|--------|--------|
| **Environment** | Python 3 |
| **Region** | Singapore (or closest to you) |
| **Branch** | `main` |
| **Root directory** | *(leave empty)* |
| **Build command** | `pip install --upgrade pip && pip install -r requirements.txt && python -m src.ingest` |
| **Start command** | `python -m streamlit run src/app.py --server.port=$PORT --server.address=0.0.0.0 --server.headless=true --browser.gatherUsageStats=false` |

**Environment variables**

| Key | Value | Secret? |
|-----|--------|---------|
| `PYTHON_VERSION` | `3.12.7` | no |
| `USE_LLM` | `true` | no |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | no |
| `GROQ_API_KEY` | your key | **yes** |
| `HF_TOKEN` | optional | yes |

---

## RAM and plan

The service loads **sentence-transformers/all-MiniLM-L6-v2** and **Chroma** in memory.

| Plan | RAM | Notes |
|------|-----|--------|
| Free | 512 MB | Often **OOM** on first question; not recommended for demos. |
| **Starter** | 2 GB | Recommended in `render.yaml`. |

If the deploy succeeds but the app crashes when you ask a question, upgrade to **Starter**.

---

## What happens on each deploy

1. **Build:** install deps → run ingest → writes `data/chroma/` and `data/.hf_cache/` into the deploy image.
2. **Run:** Streamlit listens on Render’s `$PORT`.
3. **Cold start:** After idle spin-down (free/starter), the first page load can take **30–60+ seconds**.

Re-deploy whenever you change `data/sources.csv` or ingestion logic so the index rebuilds.

---

## Persistence

- Index and model cache live in the **deploy filesystem**, not Git.
- They survive **restarts** but are **rebuilt on every new deploy**.
- For a long-lived index without rebuilding every deploy, attach a [Render persistent disk](https://render.com/docs/disks) on `data/` (paid) and run ingest once on that disk.

---

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| **Build fails** on ingest | Check build logs: Groww URLs must be reachable from Render; retry deploy. |
| **“Index not found”** in UI | Build command did not run ingest or failed silently — fix build logs and redeploy. |
| **502 / worker killed** | Upgrade plan (RAM) or set `USE_LLM=false` to skip Groq (extractive still uses MiniLM). |
| **Groq errors** | Set `GROQ_API_KEY`; use `openai/gpt-oss-20b` (not `llama-3.3-70b-versatile`). |
| **Slow first query** | Normal: model load + Chroma open after spin-up. |

---

## Security

- Never commit `.env`. Set secrets only in Render **Environment**.
- Rotate keys if they were ever pasted in chat or committed by mistake.

---

## Local vs Render

| | Local | Render |
|---|--------|--------|
| URL | `http://localhost:8501` | `https://<service>.onrender.com` |
| Index | `python -m src.ingest` once | Built in **Build command** each deploy |
| Secrets | `.env` | Render env vars |