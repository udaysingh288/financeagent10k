# 🚀 FinanceAI Streamlit Cloud Deployment Guide

**Quick Summary:** Deploy your FinanceAI app to Streamlit Cloud in 15 minutes with local ChromaDB persistence.

---

## What You're Deploying

A multi-agent financial analysis system that:
- 🤖 Uses 4 specialized agents (Conversation, Retriever, Market Data, Analyst)
- 📊 Analyzes SEC 10-K filings via RAG
- 💰 Integrates live market data (yfinance)
- 📈 Returns structured financial reports with source citations
- ✅ Includes built-in evaluation/tracing (LangSmith)

**Tech Stack:**
- Frontend: Streamlit
- Vector DB: ChromaDB (local, ephemeral)
- LLM: Claude 3.5 Sonnet
- Embeddings: HuggingFace (no API key needed)
- Data: PDF 10-Ks indexed from `data/` folder

---

## Pre-Flight Checklist

Before deploying, ensure:

```bash
# 1. All files exist
ls -la .streamlit/config.toml          # ✓
ls -la .streamlit/secrets.toml.example # ✓
ls -la app.py                          # ✓
ls -la requirements.txt                # ✓
ls -la agents/__init__.py              # ✓
ls -la data/KO.pdf                     # ✓
ls -la data/amzn.pdf                   # ✓

# 2. Files are committed to Git
git status                             # Should be clean
git log --oneline -5                   # Latest commits

# 3. Test locally
pip install -r requirements.txt
python index_documents.py
streamlit run app.py
# Test a query: "What is KO's net income?"
```

---

## 5-Minute Deployment

### 1. Push to GitHub
```bash
cd /Users/drdre/Desktop/AI\ Projects/FinanceAIProject
git add .
git commit -m "chore: prepare for Streamlit Cloud deployment"
git push origin main
```

### 2. Deploy to Streamlit Cloud
1. Go to [share.streamlit.io](https://share.streamlit.io)
2. Sign in with GitHub
3. Click "New app" → Select repo → main branch → `app.py`
4. Click "Deploy!"
5. Wait 3-5 minutes for build

### 3. Add Secrets
Once deployed:
1. Click menu (⋮) → Settings → Secrets
2. Paste:
```toml
ANTHROPIC_API_KEY = "sk-ant-..."
LANGCHAIN_API_KEY = "ls_..."
LANGCHAIN_PROJECT = "FinanceAI-10K-RAG"
LANGCHAIN_TRACING_V2 = "true"
```
3. Click Save
4. App restarts with secrets loaded

### 4. Verify
- App loads at `https://<username>-financeaiproject.streamlit.app` (or similar URL)
- Try query: "What is Amazon's revenue?"
- Response appears in 10-15 seconds
- Sidebar shows indexed documents

**Done!** 🎉

---

## Architecture: How It Works on Streamlit Cloud

### Data Flow

```
User Query
    ↓
[Conversation Agent] — Understands intent, detects ticker
    ↓
[Retriever Agent] — Vector search in ChromaDB
    ↓
[Market Data Agent] — Fetch live price/metrics via yfinance
    ↓
[Analyst Agent] — Structure response with citations
    ↓
Formatted Report + Source Chunks + Evaluation Metrics
```

### Storage Architecture

**Local to Streamlit Container:**
```
/app/
├── .chroma_db/          ← Vector store (persists within container)
├── data/                ← PDF files (from Git)
├── agents/              ← Agent code
└── app.py               ← Main app
```

**On First Deploy:**
- ChromaDB indexes all PDFs (2-3 minutes)
- Creates `.chroma_db/` with embeddings
- Subsequent queries use cached vectors

**On Redeploy:**
- New container = fresh `.chroma_db/`
- Rebuilds from source PDFs automatically
- ~3 min rebuild time

### Why Local ChromaDB?

| Approach | Pros | Cons |
|----------|------|------|
| **Local ChromaDB** (current) | No setup, no cost, simple | Rebuilds on redeploy (~3 min) |
| Pinecone/Weaviate | Persists across deploys | $$ monthly cost, setup |
| DuckDB | Lightweight, persists | Learning curve |

**Recommendation:** Use local for MVP/POC. If rebuild time becomes issue, migrate to managed DB.

---

## Configuration Files

### `.streamlit/config.toml`
Theme and UX settings (already created):
- Blue color scheme
- Minimal toolbar
- CORS enabled
- Max upload: 200 MB

### `.streamlit/secrets.toml.example`
Template for secrets (user fills in Streamlit Cloud UI):
```toml
ANTHROPIC_API_KEY = "sk-ant-..."
LANGCHAIN_API_KEY = "ls_..."
```

### Environment Variable Priority
```
1. st.secrets.get("KEY")       ← Streamlit Cloud (priority)
2. os.getenv("KEY")            ← .env file (local dev)
3. Default fallback            ← Hardcoded default
```

**App updated to use this pattern.** ✅

---

## Performance Profile

| Stage | Time | Notes |
|-------|------|-------|
| **Cold Start (first load after deploy)** | 2-3 min | ChromaDB indexing PDFs |
| **Warm Start (subsequent loads)** | <5 sec | App already running |
| **First Query** | 10-15 sec | Agent pipeline + API calls |
| **Subsequent Queries** | 8-12 sec | Slightly faster due to caching |

**Breakdown of query time:**
- 1-2 sec: Agent reasoning
- 2-3 sec: Vector search
- 3-4 sec: Claude API
- 1-2 sec: Formatting

---

## Cost Estimate

**Anthropic API Costs:**
- ~$0.02-0.05 per query (average)
- 100 queries/day = $2-5/day
- Monthly: $60-150 (depends on usage)

**Streamlit Cloud:**
- Free tier: up to 3 apps, 1GB RAM per app
- Paid tier: $5-200/month (optional)

**Recommendation:** Monitor first month, set spending alert at $20/month.

---

## Troubleshooting

**"ANTHROPIC_API_KEY not found"**
→ Add to Streamlit Secrets (Settings → Secrets)

**"No embeddings found" / slow first load**
→ Normal! First load indexes PDFs (2-3 min). Wait it out.

**"ModuleNotFoundError: agents"**
→ Ensure `agents/__init__.py` committed to Git

**"data/KO.pdf not found"**
→ Commit PDFs: `git add data/*.pdf && git push`

**Queries timeout (>15 min)**
→ Streamlit limit. Reduce agent complexity or upgrade container.

**See `DEPLOYMENT.md` for 10+ more scenarios.**

---

## Next Steps

### Immediate
- [ ] Follow `DEPLOY_CHECKLIST.md`
- [ ] Test live URL with stakeholders
- [ ] Set Anthropic spending alert

### Short Term (Week 1)
- [ ] Gather feedback on response quality
- [ ] Monitor API costs
- [ ] Fix any integration issues

### Medium Term (Week 2+)
- [ ] Add more 10-K filings to `data/`
- [ ] Tune retrieval (top_k, chunk size)
- [ ] Implement custom report templates

### Long Term
- [ ] Migrate to persistent vector DB if needed
- [ ] Add more agents (tax analyst, ESG analyzer)
- [ ] Build admin dashboard for monitoring

---

## Support & Resources

| Need | Link |
|------|------|
| Streamlit Cloud Docs | https://docs.streamlit.io/deploy/streamlit-cloud |
| ChromaDB Guide | https://docs.trychroma.com/ |
| Anthropic API Ref | https://docs.anthropic.com/ |
| LangSmith | https://docs.smith.langchain.com/ |

---

## Files in This Deployment

```
FinanceAIProject/
├── .streamlit/
│   ├── config.toml                 ← UI configuration
│   └── secrets.toml.example        ← Secrets template
├── agents/                         ← Multi-agent pipeline
│   ├── __init__.py
│   ├── conversation_agent.py
│   ├── retriever_agent.py
│   ├── market_data_agent.py
│   ├── analyst_agent.py
│   ├── evaluators.py
│   ├── state.py
│   ├── graph.py
│   └── metrics.py
├── data/                           ← SEC 10-K PDFs
│   ├── KO.pdf
│   └── amzn.pdf
├── app.py                          ← Main Streamlit app (updated for cloud)
├── index_documents.py              ← Document indexing script
├── requirements.txt                ← Python dependencies
├── .gitignore                      ← Excludes .env, .chroma_db
├── README.md                       ← Quick start
├── DEPLOYMENT.md                   ← Detailed deployment guide
├── DEPLOY_CHECKLIST.md             ← Step-by-step checklist
├── PITCH_GUIDE.md                  ← 10-min stakeholder pitch
└── STREAMLIT_CLOUD_GUIDE.md        ← This file
```

---

## You're Ready! 🚀

Follow `DEPLOY_CHECKLIST.md` to go live in 15 minutes.

Questions? See `DEPLOYMENT.md` for detailed troubleshooting.

Good luck with your FinanceAI launch!
