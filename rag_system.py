"""
RAG System for Policy Q&A
Uses local embeddings (free) and Google Gemini API (generous free tier)
"""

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

# Load environment variables
load_dotenv()


@dataclass
class Document:
    """Represents a document chunk with metadata"""
    content: str
    source: str
    chunk_id: int


class DocumentChunker:
    """
    Handles intelligent document chunking with overlap.

    Chunk Size Rationale:
    - 500 characters chosen for balance between context and precision
    - Smaller chunks (200-300): Too fragmented, lose context
    - Larger chunks (1000+): Too broad, retrieval less precise
    - 500 chars ≈ 125 tokens, well within embedding model limits
    - Overlap of 50 chars ensures continuity across chunk boundaries
    """

    def __init__(self, chunk_size: int = 500, overlap: int = 50):
        self.chunk_size = chunk_size
        self.overlap = overlap

    def chunk_text(self, text: str, source: str) -> List[Document]:
        """
        Split text into overlapping chunks at sentence boundaries.
        This preserves semantic meaning better than hard character splits.
        """
        # Clean and normalize text
        text = self._clean_text(text)

        # Split into sentences first
        sentences = re.split(r'(?<=[.!?])\s+', text)

        chunks = []
        current_chunk = ""
        chunk_id = 0

        for sentence in sentences:
            # If adding this sentence exceeds chunk size, save current chunk
            if len(current_chunk) + len(sentence) > self.chunk_size and current_chunk:
                chunks.append(Document(
                    content=current_chunk.strip(),
                    source=source,
                    chunk_id=chunk_id
                ))
                chunk_id += 1

                # Start new chunk with overlap from previous
                current_chunk = current_chunk[-self.overlap:] + " " + sentence
            else:
                current_chunk += " " + sentence

        # Add the last chunk
        if current_chunk.strip():
            chunks.append(Document(
                content=current_chunk.strip(),
                source=source,
                chunk_id=chunk_id
            ))

        return chunks

    def _clean_text(self, text: str) -> str:
        """Remove extra whitespace and normalize text"""
        # Remove multiple spaces
        text = re.sub(r'\s+', ' ', text)
        # Remove multiple newlines
        text = re.sub(r'\n+', '\n', text)
        return text.strip()


class RAGSystem:
    """
    Retrieval-Augmented Generation system for policy Q&A.
    Uses local embeddings and FAISS for efficient similarity search.
    """

    def __init__(self, data_dir: str = "data", embedding_model: str = "all-MiniLM-L6-v2", use_gemini: bool = True):
        """
        Initialize RAG system.

        Args:
            data_dir: Directory containing policy documents
            embedding_model: Sentence transformer model name
                           'all-MiniLM-L6-v2' is lightweight and fast (local, free)
            use_gemini: Whether to use Gemini API for generation (default: True)
        """
        self.data_dir = Path(data_dir)
        self.documents: List[Document] = []
        self.chunker = DocumentChunker()
        self.use_gemini = use_gemini

        print("Loading embedding model (this may take a moment on first run)...")
        self.embedding_model = SentenceTransformer(embedding_model)
        print(f"✓ Loaded embedding model: {embedding_model}")

        # Initialize Gemini if enabled
        self.gemini_api_key = None
        self.gemini_api_url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite:generateContent"

        if use_gemini:
            api_key = os.getenv("GOOGLE_API_KEY")
            if not api_key:
                print("⚠ Warning: GOOGLE_API_KEY not found in environment variables.")
                print("  Please set it in .env file or export GOOGLE_API_KEY='your_key'")
                print("  Falling back to simulated responses.")
                self.use_gemini = False
            else:
                self.gemini_api_key = api_key
                print("✓ Gemini API configured successfully (Model: Gemini 2.5 Flash Lite)")

        self.index: Optional[faiss.Index] = None
        self.embeddings: Optional[np.ndarray] = None

    def load_documents(self) -> None:
        """Load and chunk all policy documents from data directory"""
        print(f"\nLoading documents from {self.data_dir}...")

        if not self.data_dir.exists():
            raise FileNotFoundError(f"Data directory not found: {self.data_dir}")

        # Load all .txt files
        for file_path in self.data_dir.glob("*.txt"):
            print(f"  Loading: {file_path.name}")
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()

            # Chunk the document
            chunks = self.chunker.chunk_text(text, source=file_path.name)
            self.documents.extend(chunks)
            print(f"    → Created {len(chunks)} chunks")

        print(f"\n✓ Loaded {len(self.documents)} total chunks from {len(list(self.data_dir.glob('*.txt')))} documents")

    def build_index(self) -> None:
        """Create FAISS index from document embeddings"""
        if not self.documents:
            raise ValueError("No documents loaded. Call load_documents() first.")

        print("\nGenerating embeddings for all chunks...")
        texts = [doc.content for doc in self.documents]

        # Generate embeddings (local, no API calls)
        self.embeddings = self.embedding_model.encode(
            texts,
            show_progress_bar=True,
            convert_to_numpy=True
        )

        print(f"✓ Generated embeddings: shape {self.embeddings.shape}")

        # Create FAISS index for fast similarity search
        dimension = self.embeddings.shape[1]
        self.index = faiss.IndexFlatL2(dimension)  # L2 distance
        self.index.add(self.embeddings)

        print(f"✓ Built FAISS index with {self.index.ntotal} vectors")

    def retrieve(self, query: str, top_k: int = 3) -> List[Tuple[Document, float]]:
        """
        Retrieve most relevant document chunks for a query.

        Args:
            query: User question
            top_k: Number of top chunks to retrieve

        Returns:
            List of (Document, similarity_score) tuples
        """
        if self.index is None:
            raise ValueError("Index not built. Call build_index() first.")

        # Embed the query
        query_embedding = self.embedding_model.encode([query], convert_to_numpy=True)

        # Search for similar documents
        distances, indices = self.index.search(query_embedding, top_k)

        # Return documents with their similarity scores
        results = []
        for idx, distance in zip(indices[0], distances[0]):
            if idx < len(self.documents):  # Ensure valid index
                doc = self.documents[idx]
                # Convert L2 distance to similarity score (lower distance = higher similarity)
                similarity = 1 / (1 + distance)
                results.append((doc, similarity))

        return results

    def generate_answer_v1(self, query: str, top_k: int = 3) -> Dict:
        """
        VERSION 1: Initial prompt design.

        Basic approach with simple instruction to answer from context.
        Issues with V1:
        - May hallucinate when info is missing
        - No clear structure for "I don't know"
        - Doesn't cite sources well
        """
        retrieved_docs = self.retrieve(query, top_k)

        # Check if we found relevant documents
        if not retrieved_docs or retrieved_docs[0][1] < 0.3:  # Low similarity threshold
            return self._handle_no_relevant_docs(query, version="v1")

        # Build context from retrieved documents
        context = self._build_context(retrieved_docs)

        # VERSION 1 PROMPT - Basic
        prompt = f"""Answer the following question based on the provided policy documents.

POLICY CONTEXT:
{context}

QUESTION: {query}

ANSWER:"""

        # Generate answer using Gemini or simulation
        answer = self._call_llm(prompt, query, retrieved_docs, version="v1")

        return {
            "answer": answer,
            "sources": [doc.source for doc, _ in retrieved_docs],
            "retrieved_chunks": len(retrieved_docs),
            "prompt_version": "v1",
            "context": context
        }

    def generate_answer_v2(self, query: str, top_k: int = 3) -> Dict:
        """
        VERSION 2: Improved prompt design.

        Improvements over V1:
        1. Explicit instruction to ONLY use provided context
        2. Clear format for "information not available"
        3. Request for source citations
        4. Structured output format
        5. Explicit hallucination prevention
        6. Bullet point format for clarity
        """
        retrieved_docs = self.retrieve(query, top_k)

        # Check if we found relevant documents
        if not retrieved_docs or retrieved_docs[0][1] < 0.3:
            return self._handle_no_relevant_docs(query, version="v2")

        # Build context from retrieved documents
        context = self._build_context(retrieved_docs)

        # VERSION 2 PROMPT - Improved with clear constraints
        prompt = f"""You are a helpful policy assistant. Your job is to answer questions ONLY based on the provided policy documents.

IMPORTANT INSTRUCTIONS:
1. Answer ONLY using information from the POLICY CONTEXT below
2. If the answer is not in the provided context, say "I don't have information about this in the available policies"
3. Do NOT make up or infer information
4. Cite the specific policy (Refund/Cancellation/Shipping) in your answer
5. Use bullet points for clarity
6. Be concise but complete

POLICY CONTEXT:
{context}

QUESTION: {query}

ANSWER (use this format):
**Answer:**
[Your answer here using bullet points if multiple points]

**Source:** [Which policy document(s) this information comes from]

**Note:** [Any important caveats or limitations, if applicable]"""

        # Generate answer using Gemini or simulation
        answer = self._call_llm(prompt, query, retrieved_docs, version="v2")

        return {
            "answer": answer,
            "sources": [doc.source for doc, _ in retrieved_docs],
            "retrieved_chunks": len(retrieved_docs),
            "prompt_version": "v2_improved",
            "context": context
        }

    def _build_context(self, retrieved_docs: List[Tuple[Document, float]]) -> str:
        """Build context string from retrieved documents"""
        context_parts = []
        for i, (doc, score) in enumerate(retrieved_docs, 1):
            context_parts.append(
                f"[Source {i}: {doc.source}]\n{doc.content}\n"
            )
        return "\n".join(context_parts)

    def _handle_no_relevant_docs(self, query: str, version: str) -> Dict:
        """Handle case when no relevant documents are found"""
        if version == "v1":
            answer = "I don't have enough information to answer this question based on the available policies."
        else:  # v2
            answer = """**Answer:**
I don't have information about this in the available policies.

**Source:** None - This question is outside the scope of the Refund, Cancellation, and Shipping policies.

**Note:** This question may require information from other company policies or resources not currently available."""

        return {
            "answer": answer,
            "sources": [],
            "retrieved_chunks": 0,
            "prompt_version": version,
            "context": "",
            "note": "No relevant documents found (similarity threshold not met)"
        }

    def _call_llm(self, prompt: str, query: str, retrieved_docs: List[Tuple[Document, float]], version: str) -> str:
        """
        Call LLM (Gemini REST API or fallback to simulation) to generate answer.

        Args:
            prompt: The formatted prompt with context and instructions
            query: Original user query
            retrieved_docs: Retrieved document chunks
            version: Prompt version ("v1" or "v2")

        Returns:
            Generated answer string
        """
        if self.use_gemini and self.gemini_api_key:
            try:
                headers = {
                    'Content-Type': 'application/json',
                    'X-goog-api-key': self.gemini_api_key
                }

                payload = {
                    "contents": [
                        {
                            "parts": [
                                {
                                    "text": prompt
                                }
                            ]
                        }
                    ]
                }

                response = requests.post(
                    self.gemini_api_url,
                    headers=headers,
                    json=payload,
                    timeout=30
                )

                if response.status_code == 200:
                    result = response.json()
                    # Extract text from response
                    if 'candidates' in result and len(result['candidates']) > 0:
                        candidate = result['candidates'][0]
                        if 'content' in candidate and 'parts' in candidate['content']:
                            parts = candidate['content']['parts']
                            if len(parts) > 0 and 'text' in parts[0]:
                                return parts[0]['text']

                    print(f"⚠ Unexpected response format from Gemini API")
                    return "[SIMULATED] " + self._simulate_llm_response(prompt, query, retrieved_docs, version)
                else:
                    print(f"⚠ Gemini API error: {response.status_code} - {response.text}")
                    print("  Falling back to simulated response...")
                    return "[SIMULATED] " + self._simulate_llm_response(prompt, query, retrieved_docs, version)

            except Exception as e:
                print(f"⚠ Gemini API error: {e}")
                print("  Falling back to simulated response...")
                return "[SIMULATED] " + self._simulate_llm_response(prompt, query, retrieved_docs, version)
        else:
            # Fallback to simulation
            return "[SIMULATED] " + self._simulate_llm_response(prompt, query, retrieved_docs, version)

    def _simulate_llm_response(self, prompt: str, query: str, retrieved_docs: List[Tuple[Document, float]], version: str) -> str:
        """
        Simulate LLM response based on retrieved context.
        Used as fallback when Gemini API is not available.

        This simulation demonstrates the expected behavior.
        """
        query_lower = query.lower()

        # Extract relevant information from retrieved docs
        context_text = " ".join([doc.content for doc, _ in retrieved_docs]).lower()

        # Simulate intelligent responses based on query patterns
        if "refund" in query_lower and "electronics" in query_lower:
            if version == "v1":
                return "Electronics can be refunded within 45 days if unopened, or 15 days if opened. A 15% restocking fee applies to opened items."
            else:
                return """**Answer:**
• Unopened electronics: 45-day return window
• Opened electronics: 15-day return window
• Opened items incur a 15% restocking fee
• Must include all original accessories, manuals, and packaging

**Source:** Refund Policy (Section 2.1 - Electronics and Gadgets)

**Note:** Software licenses cannot be refunded once activated."""

        elif "cancel" in query_lower and ("2 hours" in query_lower or "immediately" in query_lower or "how" in query_lower):
            if version == "v1":
                return "You can cancel orders within 2 hours directly from your account with no fee. After 2 hours, you need to contact customer service."
            else:
                return """**Answer:**
• Within 0-2 hours: Self-service cancellation through your account (Account > Orders > Cancel Order)
• No cancellation fee for immediate cancellations
• Full refund processed within 1-3 business days
• After 2 hours: Must contact customer service

**Source:** Cancellation Policy (Section 2.1 and 4.1)

**Note:** Once an order ships, cancellation is not possible and standard refund policy applies instead."""

        elif "shipping" in query_lower and ("free" in query_lower or "cost" in query_lower):
            if version == "v1":
                return "Free shipping is available on orders over $100. Standard shipping costs $6.99 for orders under $50."
            else:
                return """**Answer:**
• Orders over $100: FREE standard shipping
• Orders $50-$100: $4.99 standard shipping
• Orders under $50: $6.99 standard shipping
• Free expedited shipping on orders over $200

**Source:** Shipping Policy (Section 2.1 - Standard Shipping)

**Note:** TechShop Plus members get free standard shipping on all orders with no minimum."""

        elif "international" in query_lower or "customs" in query_lower or "duties" in query_lower:
            if version == "v1":
                return "International shipping is available to over 100 countries. Customers are responsible for customs duties and taxes."
            else:
                return """**Answer:**
• Available to 100+ countries worldwide
• Customers responsible for all customs duties, taxes, and brokerage fees
• Charges vary by destination country (typically 0-30% of product value)
• Package value declared honestly (legal requirement)
• TechShop cannot predict exact charges

**Source:** Shipping Policy (Section 4.4 - Customs and Duties)

**Note:** Contact your local customs office for specific duty estimates before ordering."""

        elif "track" in query_lower or "tracking" in query_lower:
            if version == "v1":
                return "Tracking numbers are sent via email when your order ships. You can also view tracking in your account order history."
            else:
                return """**Answer:**
• Tracking number sent via email when order ships
• Also available in your account under "Order History"
• Updates every 24 hours minimum
• Real-time tracking for Express/Overnight orders

**Source:** Shipping Policy (Section 5.1 - Tracking Information)

**Note:** If tracking hasn't updated in 48 hours, contact shipping@techshop.com for investigation."""

        else:
            # Generic response based on what's in context
            if version == "v1":
                return "Based on the available policies, I can provide information about refunds, cancellations, and shipping. Please ask a more specific question."
            else:
                return """**Answer:**
I don't have specific information to fully answer this question in the available context.

**Source:** Multiple policies may be relevant - please ask a more specific question about:
• Refund procedures and eligibility
• Order cancellation process and fees
• Shipping options and delivery times

**Note:** For questions not covered in these policies, please contact customer service directly."""


def main():
    """Main demonstration of RAG system"""
    print("=" * 70)
    print("RAG SYSTEM FOR POLICY Q&A")
    print("=" * 70)

    # Initialize system
    rag = RAGSystem(data_dir="data")

    # Load and process documents
    rag.load_documents()
    rag.build_index()

    print("\n" + "=" * 70)
    print("SYSTEM READY - Interactive Q&A Mode")
    print("=" * 70)
    print("\nExample questions:")
    print("  • What is the refund policy for electronics?")
    print("  • How do I cancel an order?")
    print("  • What are the shipping costs?")
    print("  • Do you ship internationally?")
    print("\nType 'quit' to exit\n")

    while True:
        query = input("Question: ").strip()

        if query.lower() in ['quit', 'exit', 'q']:
            print("\nGoodbye!")
            break

        if not query:
            continue

        print("\n--- Using IMPROVED Prompt (v2) ---")
        result = rag.generate_answer_v2(query, top_k=3)

        print(f"\n{result['answer']}")
        print(f"\n[Retrieved {result['retrieved_chunks']} relevant chunks]")
        print("-" * 70 + "\n")


if __name__ == "__main__":
    main()
