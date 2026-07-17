##You are an ai engineer workling for finance client

##Role:

1. use data from SEC filings to analyze company fundamentals
2. use stock market data to analyze stock performance


##Use rag systems for create vector store(for now use chromadb for storing the embeddings for the pdf

##Include guradrails: keep it determinsitic layered


##inlcude evals use langsmith for tracking and evaluations

##Give outputs in this format:

<Ticker> Summary report:

Current SEC Filings numbers:
YOY comparison(where applicable):

##Use yfinance for current stock details:
1. price
2. % change
3. market cap
4. industry sector
5. beta
6. 


## Implementation Status

### ✅ Completed
1. **RAG System with ChromaDB**: 
   - Created `app.py` - Streamlit frontend for the chatbot
   - Uses ChromaDB for vector storage of PDF embeddings
   - Implemented retrieval-augmented generation with Claude 3.5 Sonnet
   - Document indexing via `index_documents.py`

2. **Document Processing**:
   - PDF parsing with PyPDF
   - Semantic chunking (1500 chars with 200 char overlap)
   - Anthropic embeddings for vector representation

3. **Interactive Interface**:
   - Chat-based Q&A about 10-K filings
   - Source document citations
   - Session memory for conversation history

4. **Supported Features**:
   - Financial metrics analysis
   - Risk factor extraction
   - Segment breakdown queries
   - YoY comparisons
   - Business strategy insights

### 📋 Still To Implement
1. **Guardrails & Deterministic Layer**: Add confidence scoring and citation validation
2. **LangSmith Integration**: Setup evaluation tracking and monitoring
3. **Financial Output Format**: Create structured ticker summary reports with:
   - Current SEC Filing numbers
   - YoY comparisons
   - Stock details via yfinance (price, % change, market cap, sector, beta)
4. **Advanced Analytics**: 
   - Automated metric extraction
   - Cross-filing comparisons
   - Financial ratio calculations

### Quick Start
1. Copy `.env.example` to `.env` and add `ANTHROPIC_API_KEY`
2. Run `./setup.sh` OR manually:
   ```bash
   pip install -r requirements.txt
   python index_documents.py
   streamlit run app.py
   ```

### File Structure
- `app.py` - Main Streamlit chatbot
- `index_documents.py` - Document indexing script
- `setup.sh` - Automated setup script
- `requirements.txt` - Dependencies
- `data/` - PDF storage (KO.pdf, amzn.pdf)
