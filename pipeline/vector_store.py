
import json
import os
import re
from pathlib import Path

import faiss
import numpy as np

from rank_bm25 import BM25Okapi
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

RRF_K = 60
DENSE_WEIGHT = 2.0
BM25_WEIGHT = 1.0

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
    """Retrieve relevant chunks using FAISS and BM25."""

    def __init__(self):

        print("Initializing retrieval service...")

        self.model = load_embedding_model()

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

        validate_chunk_sources(self.chunks)

        # Prepare BM25 keyword search
        self.tokenized_chunks = [
            self.tokenize(chunk["text"])
            for chunk in self.chunks
        ]

        self.bm25 = BM25Okapi(self.tokenized_chunks)

        print("Retrieval service initialized successfully.")
        print("Loaded vectors:", self.index.ntotal)
        print("Loaded BM25 documents:", len(self.tokenized_chunks))

    @staticmethod
    def tokenize(text):
        """Convert text into normalized lowercase word tokens."""

        tokens = re.findall(r"\b[a-z0-9]+\b", text.lower())
        normalized_tokens = []

        for token in tokens:
            # Convert common plural forms to singular.
            if token.endswith("ies") and len(token) > 4:
                token = token[:-3] + "y"
            elif (
                token.endswith("s")
                and not token.endswith(("ss", "us", "is"))
                and len(token) > 3
                and token not in {"this", "thus", "news"}
            ):
                token = token[:-1]

            normalized_tokens.append(token)

        return normalized_tokens

    def search(self, question, top_k=3):
        """Combine semantic and keyword search using RRF."""

        if not isinstance(question, str) or not question.strip():
            raise ValueError("Question must be a non-empty string.")

        if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k <= 0:
            raise ValueError("top_k must be a positive integer.")

        top_k = min(top_k, self.index.ntotal)

        # ------------------------------------------
        # A. FAISS semantic search
        # ------------------------------------------

        question_embedding = self.model.encode(
            [question],
            convert_to_numpy=True,
            normalize_embeddings=True
        )

        question_embedding = np.asarray(
            question_embedding,
            dtype="float32"
        )

        dense_scores, dense_ids = self.index.search(
            question_embedding,
            self.index.ntotal
        )

        dense_rankings = {}

        for rank, (score, chunk_id) in enumerate(
            zip(dense_scores[0], dense_ids[0]),
            start=1
        ):

            if chunk_id == -1:
                continue

            dense_rankings[int(chunk_id)] = {
                "rank": rank,
                "score": float(score)
            }

        # ------------------------------------------
        # B. BM25 keyword search
        # ------------------------------------------

        question_tokens = self.tokenize(question)

        bm25_scores = self.bm25.get_scores(question_tokens)

        bm25_order = np.argsort(bm25_scores)[::-1]
        bm25_rankings = {}
        bm25_rank = 1

        for chunk_id in bm25_order:
            score = float(bm25_scores[chunk_id])

            # Ignore documents with no BM25 keyword match.
            if score <= 0:
                continue

            bm25_rankings[int(chunk_id)] = {
                "rank": bm25_rank,
                "score": score
            }
            bm25_rank += 1

        # ------------------------------------------
        # C. Reciprocal Rank Fusion
        # ------------------------------------------

        combined_results = []

        for chunk_id in range(len(self.chunks)):

            dense_info = dense_rankings.get(chunk_id)
            bm25_info = bm25_rankings.get(chunk_id)

            rrf_score = 0.0

            if dense_info:
                rrf_score += DENSE_WEIGHT / (
                    RRF_K + dense_info["rank"]
                )

            if bm25_info:
                rrf_score += BM25_WEIGHT / (
                    RRF_K + bm25_info["rank"]
                )

            result = self.chunks[chunk_id].copy()

            result["similarity_score"] = (
                dense_info["score"] if dense_info else 0.0
            )

            result["bm25_score"] = (
                bm25_info["score"] if bm25_info else 0.0
            )

            result["dense_rank"] = (
                dense_info["rank"] if dense_info else None
            )

            result["bm25_rank"] = (
                bm25_info["rank"] if bm25_info else None
            )

            result["rrf_score"] = rrf_score

            combined_results.append(result)

        combined_results.sort(
            key=lambda item: item["rrf_score"],
            reverse=True
        )

        return combined_results[:top_k]


# --------------------------------------------------
# 7. Test retrieval service
# --------------------------------------------------

if __name__ == "__main__":

    if not INDEX_FILE.exists() or not METADATA_FILE.exists():

        summary = build_vector_store()

        print("\nVector store summary:")
        print(summary)

    retrieval = RetrievalService()

    questions = [
        "How many annual leave days do employees get?",
        "How many annual leaves do I get?",
        "How often must employees change their passwords?",
        "How many days can employees work from home?"
    ]

    for question in questions:

        print("\n" + "=" * 70)

        print("Employee question:", question)

        results = retrieval.search(question, top_k=3)

        for number, result in enumerate(results, start=1):

            print(f"\nResult {number}")

            print("Source:", result["source"])
            print("Section:", result["section"])

            print("Dense similarity:", round(
                result["similarity_score"], 4
            ))

            print("BM25 score:", round(
                result["bm25_score"], 4
            ))

            print("Dense rank:", result["dense_rank"])
            print("BM25 rank:", result["bm25_rank"])

            print("RRF score:", round(
                result["rrf_score"], 6
            ))

            print("Text:", result["text"])
