# ⚡ Quick Start: Deploy & Present in 30 Minutes

**TL;DR** — Deploy to Streamlit Cloud, then pitch to stakeholders.

---

## 🚀 Deploy in 15 Minutes

```bash
# Step 1: Commit & push (2 min)
git add .
git commit -m "ready to deploy"
git push origin main

# Step 2: Create Streamlit Cloud app (5 min)
# → Go to share.streamlit.io
# → New app → Select repo, main, app.py
# → Deploy!

# Step 3: Add secrets (2 min)
# → Click app settings → Secrets
# → Paste ANTHROPIC_API_KEY
# → Save

# Step 4: Test (2 min)
# → Try query: "What is KO's net income?"
# → Got answer? ✅ You're live!
```

**Your URL:** `https://<username>-financeaiproject.streamlit.app`

---

## 🎯 Pitch in 10 Minutes

**Use the slide:**
- **Show:** Interactive HTML slide (left = value, right = architecture)
- **Say:** Follow script in `PITCH_GUIDE.md`
- **Demo:** Live queries on deployed app (if time)

**Questions to expect + answers:**
| Q | A |
|---|---|
| How is this different from Bloomberg/FactSet? | We analyze semantic content (what they SAY), they give tickers/news |
| How accurate is it? | Every answer cited to actual 10-K. Evaluated via LangSmith. |
| Can you do other document types? | Yes, just add more PDFs to data/ folder |
| What's the cost? | ~$0.02-0.05 per query, ~$60-150/month |

---

## 📋 Checklist (Copy to Clipboard)

```
DEPLOYMENT:
- [ ] git push main
- [ ] Deploy to Streamlit Cloud (New app)
- [ ] Wait 3-5 min for build
- [ ] Add ANTHROPIC_API_KEY to Secrets
- [ ] Test query: "What is KO's net income?"

PRESENTATION:
- [ ] Copy slide link (artifact URL)
- [ ] Download as PDF (backup)
- [ ] Practice 10-min pitch
- [ ] Prepare 3 sample queries
- [ ] Have live URL ready to demo

READY?
- [ ] App is live
- [ ] Pitch is practiced
- [ ] Slide is ready
```

---

## 📁 Key Files

| File | Purpose | Read Time |
|------|---------|-----------|
| `DEPLOY_CHECKLIST.md` | Full step-by-step | 10 min |
| `PITCH_GUIDE.md` | Speaking script + Q&A | 5 min |
| `STREAMLIT_CLOUD_GUIDE.md` | Architecture deep-dive | 5 min |
| `DEPLOYMENT.md` | Troubleshooting reference | 15 min |

---

## 🎬 30-Minute Timeline

```
00:00  Open this file
00:05  Push code to GitHub (2 min)
00:07  Start Streamlit Cloud deploy (5 min, runs in background)
00:12  Add Streamlit secrets (2 min)
00:14  Download presentation slide as PDF (1 min)
00:15  Redeploy done! Test live queries (3 min)
00:18  Review PITCH_GUIDE.md (5 min)
00:23  Practice 10-min pitch (7 min)
00:30  READY TO PRESENT 🎉
```

---

## 🔑 Secrets (Paste into Streamlit Cloud)

```toml
# Required
ANTHROPIC_API_KEY = "sk-ant-..."

# Optional (for LangSmith tracking)
LANGCHAIN_API_KEY = "ls_..."
LANGCHAIN_PROJECT = "FinanceAI-10K-RAG"
LANGCHAIN_TRACING_V2 = "true"
```

---

## 📊 Presentation Slide

**Where:** Interactive HTML artifact (published to claude.ai)
- Split-screen design
- Left: Value prop + metrics
- Right: Agent architecture
- Professional finance aesthetic

**How to use:**
1. Open in browser → full screen
2. Share link with stakeholders
3. Download as PDF for backup
4. Embed in PowerPoint if needed

---

## ✅ Success Looks Like

```
✓ App loads at live URL
✓ Sidebar shows: KO, AMZN documents indexed
✓ Query returns answer in <15 sec
✓ Source citations visible
✓ No errors in logs
✓ Slide looks professional
✓ Pitch sounds confident
✓ Stakeholders impressed
```

---

## 🆘 Help

| If You Get | Then... |
|-----------|--------|
| "API key not found" | Add ANTHROPIC_API_KEY to Secrets (Settings) |
| "No embeddings" | Wait 3 min, first load indexes PDFs |
| "ModuleNotFoundError: agents" | Verify agents/__init__.py is committed |
| "data/KO.pdf not found" | Run: `git add data/*.pdf && git push` |
| Slow response (>20s) | Normal on first query after deploy |

**More help:** See `DEPLOYMENT.md` → Troubleshooting

---

## 🚀 You've Got This!

```
Deploy             Present            Impress
  ↓                 ↓                   ↓
15 min          10 min             ∞ impact
```

**Next step:** Open `DEPLOY_CHECKLIST.md` and follow it.

Good luck! 🎉
