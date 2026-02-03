#!/bin/bash

# Quick start script for RAG System Assignment

echo "================================================"
echo "RAG System - Quick Start Setup"
echo "================================================"
echo ""

# Check Python version
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is not installed. Please install Python 3.8+ first."
    exit 1
fi

PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}' | cut -d. -f1,2)
echo "✓ Found Python $PYTHON_VERSION"

# Create virtual environment
echo ""
echo "Creating virtual environment..."
python3 -m venv venv

if [ $? -ne 0 ]; then
    echo "❌ Failed to create virtual environment"
    exit 1
fi

echo "✓ Virtual environment created"

# Activate virtual environment
echo ""
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo ""
echo "Installing dependencies (this may take a few minutes)..."
pip install --upgrade pip -q
pip install -r requirements.txt -q

if [ $? -ne 0 ]; then
    echo "❌ Failed to install dependencies"
    exit 1
fi

echo "✓ Dependencies installed"

# Verify installation
echo ""
echo "Verifying installation..."
python3 -c "import sentence_transformers; import faiss; print('✓ All core packages verified')"

echo ""
echo "================================================"
echo "Setup Complete! 🎉"
echo "================================================"
echo ""
echo "⚠️  IMPORTANT: Set up your Gemini API key"
echo ""
echo "1. Get free API key from: https://makersuite.google.com/app/apikey"
echo ""
echo "2. Set up your API key:"
echo "   cp .env.example .env"
echo "   # Edit .env and add: GOOGLE_API_KEY=your_actual_key"
echo ""
echo "   Or export directly:"
echo "   export GOOGLE_API_KEY='your_actual_key'"
echo ""
echo "================================================"
echo ""
echo "Next steps:"
echo ""
echo "1. Activate the virtual environment:"
echo "   source venv/bin/activate"
echo ""
echo "2. Run the interactive Q&A:"
echo "   python rag_system.py"
echo ""
echo "3. Run evaluation:"
echo "   python evaluate.py"
echo ""
echo "4. Compare prompts:"
echo "   python evaluate.py compare"
echo ""
echo "Note: First run will download the embedding model (~80MB)"
echo "      Without API key, system will use simulated responses"
echo "================================================"
