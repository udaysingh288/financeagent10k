# ✅ Streamlit Cloud Deployment Checklist

Use this checklist to deploy FinanceAI to production on Streamlit Cloud.

---

## Pre-Deployment (Local Testing)

- [ ] **Test locally first**
  ```bash
  pip install -r requirements.txt
  python index_documents.py
  streamlit run app.py
  ```
  - [ ] App loads without errors
  - [ ] Sidebar shows indexed documents (KO, AMZN)
  - [ ] Can ask test query: "What is KO's net income?"
  - [ ] Response appears within 10-15 seconds

- [ ] **Verify environment**
  - [ ] `.env` file has `ANTHROPIC_API_KEY=sk-ant-...`
  - [ ] `data/KO.pdf` exists
  - [ ] `data/amzn.pdf` exists
  - [ ] `agents/__init__.py` exists (even if empty)

- [ ] **Check files are in repo**
  ```bash
  git status
  ```
  - [ ] `.streamlit/config.toml` is committed
  - [ ] `.streamlit/secrets.toml.example` is committed
  - [ ] `agents/` folder and all modules are committed
  - [ ] `data/` folder with PDFs is committed
  - [ ] `.gitignore` properly excludes `.env` and `.chroma_db/`

---

## GitHub Preparation

- [ ] **Push latest code to main branch**
  ```bash
  git add .
  git diff --cached  # Review changes
  git commit -m "chore: prepare for Streamlit Cloud deployment"
  git push origin main
  ```

- [ ] **Verify GitHub repo**
  - [ ] Repo is public (Streamlit Cloud requirement)
  - [ ] All required files visible on GitHub
  - [ ] No `.env` file in repo (should be gitignored)

---

## Streamlit Cloud Setup

- [ ] **Create Streamlit Cloud account**
  - [ ] Go to [share.streamlit.io](https://share.streamlit.io)
  - [ ] Sign up with GitHub
  - [ ] Grant Streamlit permission to access repos

- [ ] **Deploy new app**
  - [ ] Click "New app"
  - [ ] Select repository: `FinanceAIProject`
  - [ ] Select branch: `main`
  - [ ] Set main file: `app.py`
  - [ ] Click "Deploy"

- [ ] **Wait for deployment to complete**
  - [ ] Watch logs for build progress
  - [ ] Expected: 3-5 min for build + first ChromaDB index
  - [ ] Look for: ✓ Build succeeded

- [ ] **Access deployed app**
  - [ ] Copy URL: `https://<username>-finance-ai.streamlit.app`
  - [ ] Open in browser
  - [ ] Verify app loads (may say "indexing..." on first load)

---

## Configure Secrets

- [ ] **Add API keys to Streamlit Secrets**
  - [ ] Go to deployed app dashboard
  - [ ] Click menu (⋮) → Settings
  - [ ] Click "Secrets" tab
  - [ ] Paste the following:

```toml
ANTHROPIC_API_KEY = "sk-ant-..."

LANGCHAIN_API_KEY = "ls_..."
LANGCHAIN_PROJECT = "FinanceAI-10K-RAG"
LANGCHAIN_TRACING_V2 = "true"
```

  - [ ] Replace `sk-ant-...` with your actual Anthropic API key
  - [ ] (Optional) Replace LangSmith keys if using
  - [ ] Click "Save"

- [ ] **App will restart automatically**
  - [ ] Watch logs for successful restart
  - [ ] Look for: no "ANTHROPIC_API_KEY" errors

---

## Verify Production Deployment

- [ ] **Refresh the app**
  - [ ] Hard refresh browser (Cmd+Shift+R or Ctrl+Shift+R)
  - [ ] Wait for "indexing..." to complete (if first load)

- [ ] **Test basic functionality**
  - [ ] Test query 1: "What is Coca-Cola's net income?"
    - [ ] Should return answer with source citations
    - [ ] Response appears within 15 seconds
  - [ ] Test query 2: "Compare Amazon and Coca-Cola revenues"
    - [ ] Should compare metrics across both companies
  - [ ] Test query 3: "What are Amazon's top risk factors?"
    - [ ] Should extract risk section from AMZN 10-K

- [ ] **Check sidebar**
  - [ ] Sidebar shows "Indexed Documents"
  - [ ] Lists: KO and AMZN

- [ ] **Verify LangSmith integration** (if configured)
  - [ ] Go to [smith.langchain.com](https://smith.langchain.com)
  - [ ] Log in with your LangSmith account
  - [ ] Navigate to "Projects" → "FinanceAI-10K-RAG"
  - [ ] Should see recent traces from your test queries

---

## Post-Deployment

- [ ] **Share live URL**
  - [ ] Copy app URL: `https://<username>-finance-ai.streamlit.app`
  - [ ] Share with stakeholders for demo

- [ ] **Monitor app health**
  - [ ] Check Streamlit Cloud dashboard daily
  - [ ] Watch for any error logs
  - [ ] Monitor Anthropic API usage and costs

- [ ] **Document for team**
  - [ ] Save deployed URL to team wiki/Slack
  - [ ] Share deployment docs with team
  - [ ] Keep `DEPLOYMENT.md` and `PITCH_GUIDE.md` up to date

---

## Rollback / Emergency

**If deployment fails:**

1. Check logs in Streamlit Cloud (click app → Logs)
2. Common issues:
   - Missing `ANTHROPIC_API_KEY` in Secrets → Add it
   - Missing `agents/` module → Ensure `agents/__init__.py` committed
   - Missing PDFs → Ensure `data/` committed to Git
3. Fix locally, push to main, Streamlit will auto-redeploy

**If you need to revert:**

```bash
git revert HEAD
git push origin main
# Streamlit will auto-redeploy from main
```

---

## Cost Monitoring

- [ ] **Set up spending alert** (Anthropic Console)
  - [ ] Go to [console.anthropic.com](https://console.anthropic.com)
  - [ ] Settings → Billing
  - [ ] Set alert at $10/month (adjust as needed)

- [ ] **Track usage**
  - [ ] Monitor API usage in Anthropic Console
  - [ ] Typical cost: $0.02-0.05 per query
  - [ ] 100 queries/day ≈ $2-5/day

- [ ] **Optimize if needed**
  - [ ] If costs too high: reduce top_k results in retriever
  - [ ] Reduce chunk size in index_documents.py
  - [ ] Limit concurrent users

---

## Quick Troubleshooting

| Problem | Solution |
|---------|----------|
| "API Key not found" | Check Secrets in Streamlit Settings |
| "No embeddings found" | Wait 3 min for ChromaDB rebuild on first load |
| "data/KO.pdf not found" | Ensure PDFs committed to Git with `git add data/*.pdf` |
| "ModuleNotFoundError: agents" | Ensure `agents/__init__.py` exists and is committed |
| Slow response (>20s) | Normal for first query after deploy. Subsequent faster. |
| Memory errors | Reduce concurrent users or PDF corpus size |

---

## Success Criteria ✅

You're done when:

- [x] App loads at `https://<username>-finance-ai.streamlit.app`
- [x] Test queries return answers within 15 seconds
- [x] Sidebar shows indexed documents
- [x] No errors in app logs
- [x] API key is configured in Secrets
- [x] LangSmith dashboard shows traces (if configured)
- [x] Team has access to live URL

---

**Questions?** See `DEPLOYMENT.md` for detailed troubleshooting.
