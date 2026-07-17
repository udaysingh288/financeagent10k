# 📊 10-K Financial Document Analyzer

A RAG (Retrieval-Augmented Generation) powered chatbot for analyzing SEC 10-K filings using Streamlit and Claude AI.

## Features

- 🤖 **AI-Powered Analysis**: Uses Claude 3.5 Sonnet for intelligent document analysis
- 🔍 **Smart Retrieval**: Vector-based semantic search for accurate context retrieval
- 💬 **Interactive Chat**: Ask questions about financial documents in natural language
- 📚 **Source Citations**: View which documents provided the answer
- 📈 **Financial Focus**: Specialized prompts for analyzing business metrics, risks, and strategy

## Quick Start

### 1. Setup Environment

```bash
# Copy the example environment file
cp .env.example .env

# Add your Anthropic API key
echo "ANTHROPIC_API_KEY=your_api_key_here" >> .env
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Index Documents

The first time you run this, index all PDF documents:

```bash
python index_documents.py
```

This will:
- Load all PDFs from the `data/` folder
- Split them into semantic chunks
- Create embeddings using Claude
- Store them in a local Chroma vector database

### 4. Run the Application

```bash
streamlit run app.py
```

Then open your browser to `http://localhost:8501`

## Usage Examples

Ask questions like:
- "What are Amazon's main revenue streams according to their 10-K?"
- "What are the key risk factors mentioned by Coca-Cola?"
- "Compare the operating expenses between the two companies"
- "What was the net income for the last fiscal year?"
- "Explain the segment breakdown for revenue"

## Project Structure

```
├── app.py                 # Main Streamlit application
├── index_documents.py    # Document indexing script
├── requirements.txt      # Python dependencies
├── data/                 # PDF files folder
│   ├── KO.pdf           # Coca-Cola 10-K
│   └── amzn.pdf         # Amazon 10-K
└── .chroma_db/          # Vector store (created on first run)
```

## Technical Stack

- **Frontend**: Streamlit
- **LLM**: Anthropic Claude 3.5 Sonnet
- **Embeddings**: Anthropic Embeddings
- **Vector Store**: Chroma DB
- **Document Processing**: LangChain
- **PDF Parsing**: PyPDF

## Configuration

### Document Chunking
- Chunk size: 1500 characters
- Overlap: 200 characters
- Separators: Paragraph, line, space, character

### RAG Retrieval
- Top K results: 5 documents
- Embedding model: claude-3-5-sonnet-20241022
- LLM model: claude-3-5-sonnet-20241022
- Temperature: 0.7

## Environment Variables

- `ANTHROPIC_API_KEY`: Your Anthropic API key (required)

## Troubleshooting

### No API Key Error
```bash
# Make sure you have .env file with ANTHROPIC_API_KEY
cat .env
```

### Vector Store Not Found
```bash
# Re-index documents
python index_documents.py
```

### Memory Issues
If you have many large PDFs, adjust chunk size in `app.py`:
```python
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,  # Reduce from 1500
    chunk_overlap=150,  # Reduce from 200
)
```

## Future Enhancements

- [ ] Support for other document types (XLSX, CSV)
- [ ] Multi-language support
- [ ] Document comparison features
- [ ] Financial metric extraction and visualization
- [ ] Custom prompt templates
- [ ] Conversation history export
