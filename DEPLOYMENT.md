# 🚀 Streamlit Cloud Deployment Guide

## Architecture: Local ChromaDB on Streamlit Cloud

This deployment uses **ephemeral file storage** on Streamlit Cloud. ChromaDB persists locally within each container instance. On cold restarts, the vector database rebuilds from source PDFs (first load ~2-3 min).

**Why this works:**
- ✅ No external dependencies (no managed vector DB service)
- ✅ ChromaDB handles persistence automatically
- ✅ Scales to 5+ filings without cost overhead
- ✅ Private by default (no external services)

---

## Step-by-Step Deployment

### Step 1: Prepare Your GitHub Repository

Ensure the repo is clean and ready:

```bash
# Check git status
git status

# Add all files
git add .

# Review what you're committing
git diff --cached

# Commit with message
git commit -m "chore: prepare for Streamlit Cloud deployment"

# Push to GitHub
git push origin main
```

**Required files in repo:**
- ✅ `app.py` — Main application
- ✅ `requirements.txt` — Dependencies
- ✅ `agents/` folder with all modules
- ✅ `data/` folder with PDFs (KO.pdf, amzn.pdf)
- ✅ `.streamlit/config.toml` — UI configuration
- ✅ `.streamlit/secrets.toml.example` — Secrets template
- ✅ `.gitignore` — Excludes .env, .chroma_db/, .venv/

**NOT committed (ignored):**
- ❌ `.env` — Use Streamlit Secrets instead
- ❌ `.chroma_db/` — Rebuilds on first deploy
- ❌ `.venv/` — Python venv

---

### Step 2: Create Streamlit Cloud Account

1. Go to [Streamlit Cloud](https://share.streamlit.io)
2. Sign up with GitHub (or existing account)
3. Grant Streamlit permission to access your GitHub repositories

---

### Step 3: Deploy Your App

1. Click **"New app"** button in Streamlit Cloud dashboard
2. Select:
   - **Repository:** Your FinanceAIProject repo
   - **Branch:** `main`
   - **Main file path:** `app.py`
3. Click **"Deploy!"**

**What happens next:**
- Build starts (logs visible in dashboard)
- Dependencies install from `requirements.txt`
- First user loads the app
- ChromaDB rebuilds from `data/` PDFs (~2-3 min on first load)
- App is live! 🎉

---

### Step 4: Configure Streamlit Cloud Secrets

**CRITICAL:** API keys go in Streamlit Secrets, NOT `.env`

1. Go to your deployed app dashboard
2. Click **⋮ (menu) → Settings**
3. Under "Secrets", paste this into the text editor:

```toml
# Required: Anthropic API Key
ANTHROPIC_API_KEY = "sk-ant-..."

# Optional: LangSmith Monitoring
LANGCHAIN_API_KEY = "ls_..."
LANGCHAIN_PROJECT = "FinanceAI-10K-RAG"
LANGCHAIN_TRACING_V2 = "true"
```

4. Click **Save**
5. App restarts automatically with secrets loaded

---

### Step 5: Verify Deployment

1. Wait for app to reload (check logs)
2. Try a test query: "What is KO's net income?"
3. Verify response appears within 10-15 seconds (first load slower due to ChromaDB rebuild)
4. Check sidebar for indexed documents

**Expected behavior:**
- First load: 2-3 min (ChromaDB indexing)
- Subsequent queries: 10-15 sec
- No errors in logs related to missing PDFs or API keys

---

## Local Development (Before Deploy)

Test locally first to catch errors:

```bash
# Copy env template
cp .env.example .env

# Add your Anthropic key
echo "ANTHROPIC_API_KEY=sk-ant-..." >> .env

# Install deps
pip install -r requirements.txt

# Index documents (one-time)
python index_documents.py

# Run app locally
streamlit run app.py
```

Visit `http://localhost:8501` and test queries.

---

## ChromaDB Persistence on Streamlit Cloud

**How it works:**
- `.chroma_db/` directory is created on first app load
- ChromaDB stores vectors in this local directory
- Persists across container restarts (same instance)
- **Rebuilds** on app redeploy (new container, fresh `.chroma_db/`)

**If you want persistent vector store:**

Option A: **Accept the rebuild** (recommended)
- Redeploy = ~3min rebuild time
- Tradeoff: simpler, no external service

Option B: **Use managed vector DB** (future)
- Pinecone, Weaviate, or Supabase
- Persistent across deploys
- Costs $$ per month

For now, **Option A** is fine—rebuilds are acceptable for most workflows.

---

## Troubleshooting

### ❌ `ModuleNotFoundError: No module named 'agents'`
**Problem:** Agent modules can't be found.

**Solution:** 
- Ensure `agents/__init__.py` exists (even if empty)
- Verify `agents/` folder is committed to Git (check `git log --follow agents/`)
- Check repo structure: `agents/`, `data/`, `app.py` all at root level

### ❌ ChromaDB Index Not Found / Slow First Load
**Problem:** "No embeddings found" error on first load.

**Solution:** 
- On first deploy, the vector index rebuilds automatically (2-3 min)
- This is **expected and normal**
- App will work after rebuild completes
- Check logs: `Indexing documents...` → `Index created successfully`

### ❌ "ANTHROPIC_API_KEY not found" Error
**Problem:** API key missing during execution.

**Solution:**
1. Go to Streamlit Cloud app dashboard
2. Click ⋮ (menu) → **Settings**
3. Verify `ANTHROPIC_API_KEY` is in the Secrets box (not your local `.env`)
4. Click **Save** — app will restart
5. Retry your query

### ❌ PDF Files Not Loading ("data/KO.pdf not found")
**Problem:** PDFs aren't accessible.

**Solution:**
- Ensure `data/KO.pdf` and `data/amzn.pdf` are committed to Git
  ```bash
  git add data/*.pdf
  git commit -m "add PDF files"
  git push
  ```
- Verify relative path: `Path("data")` works in app
- Check file names match exactly (case-sensitive on Linux)

### ❌ App Times Out (>15 min)
**Problem:** Queries hang or timeout.

**Solution:**
- Streamlit Cloud has 15-min per-request timeout
- First response may be slow (8-10 sec) — that's normal
- If consistently >15sec, reduce agent complexity:
  - Limit retrieval to 3 chunks (vs 5)
  - Reduce chunk size in `index_documents.py` (1000 vs 1500)
  - Disable LangSmith tracing if not using

### ❌ "Memory exceeded" or OOM errors
**Problem:** App crashes with memory error.

**Solution:**
- Streamlit Cloud: 1 GB RAM limit
- Reduce concurrent users
- Limit PDF corpus size (start with 2-3 filings)
- Monitor memory in logs during deploy

### ❌ Secrets not loading / Still getting `.env` error
**Problem:** App still looking for `.env` file.

**Solution:**
```python
# Your app should use this pattern (already in updated app.py):
import streamlit as st

api_key = st.secrets.get("ANTHROPIC_API_KEY", os.getenv("ANTHROPIC_API_KEY", ""))
```

Verify app.py has this pattern. If not, update it.

---

## Performance Tips

### 1. First Deploy is Slow (Normal)
- **Expected:** 2-3 min on app first load
- **Why:** ChromaDB indexes PDFs for the first time
- **Action:** Wait it out, or watch logs to see progress

### 2. Subsequent Queries are Fast
- **Expected:** 8-12 sec per query
- **Breakdown:**
  - 1-2 sec: Agent reasoning
  - 2-3 sec: Vector search + retrieval
  - 3-4 sec: Claude API response
  - 1-2 sec: Formatting + eval

### 3. Cache Graph Initialization
- ✅ Done in updated app.py with `@st.cache_resource`
- Reduces cold start time by ~30%

### 4. Optimize Retrieval
- Reduce `top_k` in retriever from 5 to 3
- Use ticker filtering to pre-filter chunks
- Enable LangSmith caching if evaluating frequently

### 5. Monitor Costs
- Each query calls Claude API (embeddings + completion)
- Typical cost: $0.02-0.05 per query
- Track usage in [Anthropic Dashboard](https://console.anthropic.com)
- Set spending alerts if needed

---

## Files Modified for Deployment

- ✅ `.streamlit/config.toml` — UI configuration
- ✅ `.streamlit/secrets.toml.example` — Template for secrets
- ✅ `app.py` — Updated to use `st.secrets`
- ✅ `requirements.txt` — Production dependencies
- ✅ `.gitignore` — Proper exclusions
- ✅ `DEPLOYMENT.md` — This guide

---

## Quick Reference: Streamlit Cloud Limits

| Resource | Limit |
|----------|-------|
| Memory | 1 GB |
| CPU | Shared |
| Timeout per request | 15 minutes |
| App initialization | ~5 min on cold start |
| Concurrent users | Throttled (start with <5) |
| File storage | Ephemeral (rebuilt on deploy) |

---

## Live App Monitoring

Once deployed, monitor these in Streamlit Cloud:

1. **App logs:** Click app → view logs for errors
2. **Health:** Green checkmark = healthy
3. **Usage:** Track user sessions and runtime
4. **Resource:** Watch memory/CPU usage
5. **LangSmith:** Monitor queries and evaluations (if configured)

---

## See Also

- [Streamlit Cloud Docs](https://docs.streamlit.io/deploy/streamlit-cloud)
- [ChromaDB Persistence](https://docs.trychroma.com/usage/persistent-client)
- [Anthropic API Pricing](https://www.anthropic.com/pricing)
- [LangSmith Docs](https://docs.smith.langchain.com/)
