#!/bin/bash

echo "Setting up RAG system..."
echo ""

python3 -m venv venv
echo "✓ Created virtual environment"

source venv/bin/activate
echo "✓ Activated venv"

pip install -q --upgrade pip
pip install -q -r requirements.txt
echo "✓ Installed dependencies"

echo ""
echo "Setup done!"
echo ""
echo "Next steps:"
echo "1. Get API key: https://makersuite.google.com/app/apikey"
echo "2. cp .env.example .env"
echo "3. Add your key to .env"
echo "4. python rag_system.py"
