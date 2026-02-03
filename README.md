# Policy Q&A RAG System

A retrieval-augmented generation system for answering questions about company policies.

## What it does

Takes questions about refund, cancellation, and shipping policies and answers them using actual policy documents + Gemini API.

## Quick Setup

```bash
# Install dependencies
pip install -r requirements.txt

# Get API key from https://makersuite.google.com/app/apikey
# Add to .env file
cp .env.example .env
# Edit .env and add: GOOGLE_API_KEY=your_key_here

# Run it
python rag_system.py
```

## How it works

```
User Question
    ↓
Embed query → Find similar chunks in docs (FAISS)
    ↓
Build context from top 3 chunks
    ↓
Send to Gemini with structured prompt
    ↓
Get answer
```

## Files

- `rag_system.py` - Main RAG implementation
- `evaluate.py` - Testing/evaluation script
- `data/` - Policy documents (refund, cancellation, shipping)
- `requirements.txt` - Python packages needed

## Running

**Interactive mode:**
```bash
python rag_system.py
```

**Run evaluation:**
```bash
python evaluate.py
```

**Compare prompts:**
```bash
python evaluate.py compare
```

## The Prompt Engineering Part

I tested two versions:

**V1 (basic):**
```
Answer the question based on the policy documents.
CONTEXT: [chunks]
QUESTION: [query]
```

**V2 (improved):**
```
You are a policy assistant. Answer ONLY using the context below.

IMPORTANT:
- Answer ONLY from the context
- If info is missing, say "I don't have that information"
- Cite the policy document
- Use bullet points

[format requirements...]
```

V2 works way better because:
- Explicitly says "ONLY from context" → less hallucination
- Required format makes answers consistent
- Handles missing info gracefully

## Design decisions

**Chunk size: 500 chars**
- Tried 300 (too small, loses context)
- Tried 1000 (too big, less precise)
- 500 works well for these docs

**Overlap: 50 chars**
- Prevents losing info at chunk boundaries

**Model: Gemini 2.5 Flash Lite**
- Fast
- Free tier (60 req/min)
- Good enough quality for this

**Vector search: FAISS**
- Simple, fast, works well at this scale
- Could use Chroma but felt like overkill

## Evaluation

8 test questions:
- 4 answerable
- 2 partially answerable
- 2 unanswerable

System should:
- Answer correctly when info exists
- Say "I don't know" when it doesn't
- Cite sources
- Use structured format

## What could be better

**Reranking:** Right now just uses embedding similarity. Could add a cross-encoder to rerank results for better precision.

**Semantic chunking:** Currently using fixed 500 chars. Could chunk by sections/headings for better context.

**Query expansion:** Could generate variations of the question to catch more relevant chunks.

## Dependencies

- sentence-transformers → Local embeddings
- faiss-cpu → Vector search
- requests → API calls to Gemini
- python-dotenv → Load env vars

## Notes

If Gemini API isn't working (no key or error), it falls back to basic pattern matching responses (marked with `[FALLBACK]`).

First run downloads the embedding model (~80MB), takes a minute.

## Gemini API

Free tier limits:
- 60 requests/minute
- 1500 requests/day

More than enough for this project.

## What I'm proud of

The prompt engineering iteration - starting with a basic prompt that had hallucination issues, then systematically fixing it by adding explicit constraints. The difference between v1 and v2 really shows how much careful prompting matters for RAG systems.

## Time spent

About 6-7 hours total:
- Writing policy docs: 1hr
- RAG implementation: 2hr
- Prompt engineering: 1.5hr
- Evaluation: 1hr
- Documentation: 1hr
