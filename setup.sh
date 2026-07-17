#!/bin/bash

echo "🚀 Setting up 10-K RAG Analyzer..."
echo ""

# Check if .env exists
if [ ! -f .env ]; then
    echo "📝 Creating .env file..."
    cp .env.example .env
    echo ""
    echo "⚠️  Please edit .env and add your ANTHROPIC_API_KEY:"
    echo "   nano .env"
    echo ""
    read -p "Press enter once you've added your API key..."
fi

echo ""
echo "📦 Installing dependencies..."
pip install -q -r requirements.txt

echo ""
echo "🔧 Indexing documents (this may take 2-3 minutes)..."
python index_documents.py

echo ""
echo "✅ Setup complete!"
echo ""
echo "🎉 To start the app, run:"
echo "   streamlit run app.py"
