import os
import json
from typing import List, Dict, Optional, Tuple
from pathlib import Path
import numpy as np
from sentence_transformers import SentenceTransformer
import faiss
from dataclasses import dataclass
import re
from dotenv import load_dotenv
import requests

load_dotenv()


@dataclass
class Document:
    content: str
    source: str
    chunk_id: int


class DocumentChunker:
    # Using 500 char chunks with 50 char overlap
    # Tried 300 and 1000, but 500 seems to work best for these policy docs

    def __init__(self, chunk_size=500, overlap=50):
        self.chunk_size = chunk_size
        self.overlap = overlap

    def chunk_text(self, text, source):
        text = re.sub(r'\s+', ' ', text)
        sentences = re.split(r'(?<=[.!?])\s+', text)

        chunks = []
        current = ""
        chunk_id = 0

        for sentence in sentences:
            if len(current) + len(sentence) > self.chunk_size and current:
                chunks.append(Document(
                    content=current.strip(),
                    source=source,
                    chunk_id=chunk_id
                ))
                chunk_id += 1
                current = current[-self.overlap:] + " " + sentence
            else:
                current += " " + sentence

        if current.strip():
            chunks.append(Document(
                content=current.strip(),
                source=source,
                chunk_id=chunk_id
            ))

        return chunks


class RAGSystem:
    def __init__(self, data_dir="data", use_gemini=True):
        self.data_dir = Path(data_dir)
        self.documents = []
        self.chunker = DocumentChunker()
        self.use_gemini = use_gemini

        print("Loading embedding model...")
        self.embedding_model = SentenceTransformer("all-MiniLM-L6-v2")
        print(f"✓ Loaded embeddings")

        self.gemini_api_key = None
        self.gemini_url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite:generateContent"

        if use_gemini:
            api_key = os.getenv("GOOGLE_API_KEY")
            if not api_key:
                print("⚠ No API key found, using fallback responses")
                self.use_gemini = False
            else:
                self.gemini_api_key = api_key
                print("✓ Gemini API ready")

        self.index = None
        self.embeddings = None

    def load_documents(self):
        print(f"\nLoading documents from {self.data_dir}...")

        for file_path in self.data_dir.glob("*.txt"):
            print(f"  {file_path.name}")
            with open(file_path, 'r') as f:
                text = f.read()

            chunks = self.chunker.chunk_text(text, source=file_path.name)
            self.documents.extend(chunks)
            print(f"    → {len(chunks)} chunks")

        print(f"\n✓ Loaded {len(self.documents)} chunks total")

    def build_index(self):
        print("\nBuilding search index...")
        texts = [doc.content for doc in self.documents]

        self.embeddings = self.embedding_model.encode(
            texts,
            show_progress_bar=True,
            convert_to_numpy=True
        )

        dimension = self.embeddings.shape[1]
        self.index = faiss.IndexFlatL2(dimension)
        self.index.add(self.embeddings)

        print(f"✓ Index ready with {self.index.ntotal} vectors")

    def retrieve(self, query, top_k=3):
        query_embedding = self.embedding_model.encode([query], convert_to_numpy=True)
        distances, indices = self.index.search(query_embedding, top_k)

        results = []
        for idx, distance in zip(indices[0], distances[0]):
            if idx < len(self.documents):
                doc = self.documents[idx]
                similarity = 1 / (1 + distance)
                results.append((doc, similarity))

        return results

    def generate_answer(self, query, top_k=3, version="v2"):
        retrieved_docs = self.retrieve(query, top_k)

        # No relevant docs found
        if not retrieved_docs or retrieved_docs[0][1] < 0.3:
            return {
                "answer": self._no_info_response(),
                "sources": [],
                "retrieved_chunks": 0,
                "version": version
            }

        context = self._build_context(retrieved_docs)

        if version == "v1":
            prompt = f"""Answer the question based on the policy documents.

CONTEXT:
{context}

QUESTION: {query}

ANSWER:"""
        else:
            # v2 - better prompt with constraints
            prompt = f"""You are a policy assistant. Answer ONLY using the context below.

IMPORTANT:
- Answer ONLY from the context
- If info is missing, say "I don't have that information"
- Cite the policy document
- Use bullet points for clarity

CONTEXT:
{context}

QUESTION: {query}

FORMAT YOUR ANSWER LIKE THIS:
**Answer:**
[your answer with bullet points]

**Source:** [policy name]

**Note:** [any caveats if needed]"""

        answer = self._call_api(prompt, query, retrieved_docs, version)

        return {
            "answer": answer,
            "sources": [doc.source for doc, _ in retrieved_docs],
            "retrieved_chunks": len(retrieved_docs),
            "version": version
        }

    def _build_context(self, retrieved_docs):
        parts = []
        for i, (doc, score) in enumerate(retrieved_docs, 1):
            parts.append(f"[{doc.source}]\n{doc.content}\n")
        return "\n".join(parts)

    def _no_info_response(self):
        return """**Answer:**
I don't have information about this in the available policies.

**Source:** N/A

**Note:** This is outside the scope of Refund, Cancellation, and Shipping policies."""

    def _call_api(self, prompt, query, docs, version):
        if self.use_gemini and self.gemini_api_key:
            try:
                response = requests.post(
                    self.gemini_url,
                    headers={
                        'Content-Type': 'application/json',
                        'X-goog-api-key': self.gemini_api_key
                    },
                    json={
                        "contents": [{
                            "parts": [{"text": prompt}]
                        }]
                    },
                    timeout=30
                )

                if response.status_code == 200:
                    result = response.json()
                    if 'candidates' in result and result['candidates']:
                        text = result['candidates'][0]['content']['parts'][0]['text']
                        return text

                print(f"⚠ API error: {response.status_code}")
                return "[FALLBACK] " + self._fallback_response(query, docs, version)

            except Exception as e:
                print(f"⚠ API error: {e}")
                return "[FALLBACK] " + self._fallback_response(query, docs, version)
        else:
            return "[FALLBACK] " + self._fallback_response(query, docs, version)

    def _fallback_response(self, query, docs, version):
        # Basic pattern matching for demo when API unavailable
        q = query.lower()

        if "refund" in q and "electronic" in q:
            if version == "v1":
                return "Electronics: 45 days unopened, 15 days opened. 15% restocking fee."
            else:
                return """**Answer:**
• Unopened: 45 days
• Opened: 15 days
• 15% restocking fee on opened items

**Source:** Refund Policy

**Note:** Must include all accessories."""

        elif "cancel" in q and ("hour" in q or "how" in q):
            if version == "v1":
                return "Cancel within 2 hours via your account, no fee."
            else:
                return """**Answer:**
• 0-2 hours: Cancel via account (no fee)
• After 2 hours: Contact support

**Source:** Cancellation Policy"""

        elif "shipping" in q and ("cost" in q or "free" in q):
            if version == "v1":
                return "Free over $100. Under $50 is $6.99."
            else:
                return """**Answer:**
• Over $100: FREE
• $50-$100: $4.99
• Under $50: $6.99

**Source:** Shipping Policy"""

        else:
            return "Please ask about refunds, cancellations, or shipping."


def main():
    print("=" * 70)
    print("POLICY Q&A SYSTEM")
    print("=" * 70)

    rag = RAGSystem(data_dir="data")
    rag.load_documents()
    rag.build_index()

    print("\n" + "=" * 70)
    print("Ready for questions!")
    print("=" * 70)
    print("\nTry asking:")
    print("  - What's the refund policy for electronics?")
    print("  - How do I cancel an order?")
    print("  - What are shipping costs?")
    print("\nType 'quit' to exit\n")

    while True:
        query = input("Q: ").strip()

        if query.lower() in ['quit', 'exit', 'q']:
            print("\nBye!")
            break

        if not query:
            continue

        result = rag.generate_answer(query, top_k=3)

        print(f"\n{result['answer']}")
        print(f"\n[Found {result['retrieved_chunks']} relevant sections]")
        print("-" * 70 + "\n")


if __name__ == "__main__":
    main()
