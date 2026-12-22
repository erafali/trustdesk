
import json
import os
from pathlib import Path

import faiss
import numpy as np

from sentence_transformers import SentenceTransformer

from pipeline.manifest import load_manifest


# --------------------------------------------------
# 1. Project configuration
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent

CHUNKS_FILE = PROJECT_ROOT / "data" / "processed" / "chunks.jsonl"

INDEX_DIR = PROJECT_ROOT / "data" / "processed" / "vector_store"

INDEX_FILE = INDEX_DIR / "index.faiss"

METADATA_FILE = INDEX_DIR / "chunks.jsonl"

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

MODEL_CACHE = os.getenv("TRUSTDESK_MODEL_CACHE")


# --------------------------------------------------
# 2. Load document chunks
# --------------------------------------------------

def load_chunks():
    """Load document chunks from the JSONL file."""

    if not CHUNKS_FILE.exists():
        raise FileNotFoundError(
            f"Chunks file not found: {CHUNKS_FILE}"
        )

    chunks = []

    with open(CHUNKS_FILE, "r", encoding="utf-8") as file:

        for line_number, line in enumerate(file, start=1):

            if not line.strip():
                continue

            chunk = json.loads(line)

            if not chunk.get("chunk_id") or not chunk.get("text"):
                raise ValueError(
                    f"Invalid chunk at line {line_number}"
                )

            chunks.append(chunk)

    if not chunks:
        raise ValueError("No document chunks found.")

    return chunks


# --------------------------------------------------
# 3. Validate document sources
# --------------------------------------------------

def validate_chunk_sources(chunks):
    """Ensure every chunk comes from an eligible document."""

    manifest = load_manifest()

    for chunk in chunks:

        source = chunk["source"]

        if source not in manifest:
            raise ValueError(
                f"Document missing from manifest: {source}"
            )

        document = manifest[source]

        if not document["retrieval"]["eligible"]:
            raise ValueError(
                f"Document is not eligible for retrieval: {source}"
            )

        if document["status"] != "active":
            raise ValueError(
                f"Document is not active: {source}"
            )

    return manifest


# --------------------------------------------------
# 4. Load embedding model
# --------------------------------------------------

def load_embedding_model():
    """Load the Sentence Transformer model."""

    if MODEL_CACHE:

        return SentenceTransformer(
            MODEL_NAME,
            cache_folder=MODEL_CACHE
        )

    return SentenceTransformer(MODEL_NAME)


# --------------------------------------------------
# 5. Build FAISS vector store
# --------------------------------------------------

def build_vector_store():

    print("Loading document chunks...")

    chunks = load_chunks()

    manifest = validate_chunk_sources(chunks)

    print(f"Loaded {len(chunks)} eligible chunks.")

    print("Loading embedding model...")

    model = load_embedding_model()

    texts = [chunk["text"] for chunk in chunks]

    print("Generating embeddings...")

    embeddings = model.encode(
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=True
    )

    embeddings = np.asarray(
        embeddings,
        dtype="float32"
    )

    dimension = embeddings.shape[1]

    print("Embedding shape:", embeddings.shape)

    index = faiss.IndexFlatIP(dimension)

    index.add(embeddings)

    INDEX_DIR.mkdir(parents=True, exist_ok=True)

    faiss.write_index(index, str(INDEX_FILE))

    with open(METADATA_FILE, "w", encoding="utf-8") as file:

        for chunk in chunks:

            source_info = manifest[chunk["source"]]

            metadata = chunk.copy()

            metadata["title"] = source_info["title"]
            metadata["version"] = source_info["version"]
            metadata["effective_date"] = source_info["effective_date"]
            metadata["authority_level"] = source_info["authority_level"]

            file.write(
                json.dumps(metadata, ensure_ascii=False) + "\n"
            )

    print("Vector store created successfully!")

    return {
        "total_chunks": len(chunks),
        "embedding_dimension": dimension,
        "total_vectors": index.ntotal
    }


# --------------------------------------------------
# 6. Retrieval service
# --------------------------------------------------

class RetrievalService:
    """Load the vector store once and reuse it for searches."""

    def __init__(self):

        print("Initializing retrieval service...")

        # Load model only once
        self.model = load_embedding_model()

        # Load FAISS index and metadata only once
        if not INDEX_FILE.exists():
            raise FileNotFoundError(
                "FAISS index not found. Build the vector store first."
            )

        if not METADATA_FILE.exists():
            raise FileNotFoundError(
                "Chunk metadata file not found."
            )

        self.index = faiss.read_index(str(INDEX_FILE))

        self.chunks = []

        with open(METADATA_FILE, "r", encoding="utf-8") as file:

            for line in file:

                if line.strip():
                    self.chunks.append(json.loads(line))

        if self.index.ntotal != len(self.chunks):
            raise ValueError(
                "FAISS index and chunk metadata counts do not match."
            )

        # Validate sources against the current manifest
        validate_chunk_sources(self.chunks)

        print("Retrieval service initialized successfully.")
        print("Loaded vectors:", self.index.ntotal)

    def search(self, question, top_k=3):
        """Search for relevant document chunks."""

        if not isinstance(question, str) or not question.strip():
            raise ValueError("Question must be a non-empty string.")

        if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k <= 0:
            raise ValueError("top_k must be a positive integer.")

        # Convert question into an embedding
        question_embedding = self.model.encode(
            [question],
            convert_to_numpy=True,
            normalize_embeddings=True
        )

        question_embedding = np.asarray(
            question_embedding,
            dtype="float32"
        )

        # Search FAISS
        top_k = min(top_k, self.index.ntotal)

        scores, ids = self.index.search(
            question_embedding,
            top_k
        )

        results = []

        for score, chunk_id in zip(scores[0], ids[0]):

            if chunk_id == -1:
                continue

            result = self.chunks[int(chunk_id)].copy()

            result["similarity_score"] = float(score)

            results.append(result)

        return results


# --------------------------------------------------
# 7. Test retrieval service
# --------------------------------------------------

if __name__ == "__main__":

    # Build index if required
    if not INDEX_FILE.exists() or not METADATA_FILE.exists():

        summary = build_vector_store()

        print("\nVector store summary:")
        print(summary)

    # Initialize service once
    retrieval = RetrievalService()

    questions = [
        "How many annual leave days do employees get?",
        "How often must employees change their passwords?",
        "How many days can employees work from home?"
    ]

    # Reuse the same service for all questions
    for question in questions:

        print("\n" + "=" * 70)

        print("Employee question:", question)

        results = retrieval.search(question, top_k=2)

        for number, result in enumerate(results, start=1):

            print(f"\nResult {number}")
            print("Source:", result["source"])
            print("Section:", result["section"])
            print(
                "Similarity:",
                round(result["similarity_score"], 4)
            )
            print("Text:", result["text"])
