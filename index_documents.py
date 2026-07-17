"""Script to index documents for RAG system."""

from pathlib import Path
from dotenv import load_dotenv

from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings

load_dotenv()

DATA_DIR = Path("data")
PERSIST_DIR = Path(".chroma_db")

def index_documents():
    """Index all PDF documents in the data folder."""
    print("🚀 Starting document indexing...")

    # Check if data directory exists
    if not DATA_DIR.exists():
        print(f"❌ Data directory not found: {DATA_DIR}")
        return

    # Get all PDF files
    pdf_files = list(DATA_DIR.glob("*.pdf"))
    if not pdf_files:
        print("❌ No PDF files found in data folder")
        return

    print(f"📄 Found {len(pdf_files)} PDF file(s)")

    # Load documents
    documents = []
    for pdf_file in pdf_files:
        print(f"  Loading {pdf_file.name}...")
        loader = PyPDFLoader(str(pdf_file))
        docs = loader.load()
        documents.extend(docs)
        print(f"    ✓ Loaded {len(docs)} pages")

    print(f"\n📚 Total pages loaded: {len(documents)}")

    # Split documents
    print("\n✂️  Splitting documents into chunks...")
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1500,
        chunk_overlap=200,
        separators=["\n\n", "\n", " ", ""]
    )
    split_docs = text_splitter.split_documents(documents)
    print(f"✓ Created {len(split_docs)} text chunks")

    # Create embeddings and vector store
    print("\n🔧 Creating embeddings and vector store...")
    embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")

    # Remove old vector store if it exists
    if PERSIST_DIR.exists():
        print(f"  Removing old vector store at {PERSIST_DIR}")
        import shutil
        shutil.rmtree(PERSIST_DIR)

    vector_store = Chroma.from_documents(
        documents=split_docs,
        embedding=embeddings,
        persist_directory=str(PERSIST_DIR),
        collection_name="10k_documents"
    )

    print(f"✓ Vector store created at {PERSIST_DIR}")
    print("\n✅ Indexing complete! You can now run: streamlit run app.py")

if __name__ == "__main__":
    index_documents()
