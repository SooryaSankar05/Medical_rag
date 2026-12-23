from src.embeddings.embedder import get_embedding

from src.retrieval.faiss_store import search_faiss

from src.retrieval.metadata_store import (
    STORE_LOCK,
    load_store,
    visible_ids
)

from src.retrieval.reranker import rerank

from src.generation.prompt_builder import (
    NO_ANSWER,
    build_prompt
)

from src.generation.gemini_client import (
    generate_answer
)

from src.retrieval.query_expander import (
    expand_query
)

from src.retrieval.bm25_retriever import (
    build_bm25,
    search_bm25
)

import time

from src.retrieval.question_rewriter import (
    rewrite_question
)

# =========================
# Search Data
# =========================

def reload():
    """Load the index from disk. Call after adding a PDF."""
    global _store
    with STORE_LOCK:
        index, metadata = load_store()
        _store = (index, metadata, build_bm25(metadata))


reload()

# =========================
# Main Pipeline
# =========================

def ask_question(
    question,
    chat_history=None,
    user_id=None
):

    # =========================
    # Rewrite Follow-up Questions
    # =========================

    standalone_question = rewrite_question(
        question,
        chat_history
    )

    print("\nSTANDALONE QUESTION:")
    print(standalone_question)

    # =========================
    # Query Expansion
    # =========================

    expanded_queries = expand_query(
        standalone_question
    )

    # =========================
    # Hybrid Retrieval
    # =========================

    print("[RETRIEVAL] Starting hybrid retrieval")
    retrieval_start = time.time()
    all_indices = set()

    # One snapshot, so a reload mid-question cannot mix old and new data
    index, metadata, bm25 = _store
    allowed = visible_ids(metadata, user_id)

    for query in expanded_queries:

        query_embedding = get_embedding(
            query
        )

        distances, faiss_indices = search_faiss(
            index,
            query_embedding,
            top_k=10,
            allowed=allowed
        )

        for idx in faiss_indices[0]:

            if idx >= 0:
                all_indices.add(
                    int(idx)
                )

        bm25_indices = search_bm25(
            bm25,
            query,
            top_k=10,
            allowed=allowed
        )

        for idx in bm25_indices:

            all_indices.add(
                int(idx)
            )

    # =========================
    # Indices -> Chunks
    # =========================

    retrieved_chunks = [metadata[idx] for idx in all_indices]

    # =========================
    # Reranking
    # =========================

    reranked_chunks = rerank(
        standalone_question,
        retrieved_chunks,
        top_n=3
    )

    retrieval_end = time.time()
    retrieval_time = retrieval_end - retrieval_start

    # =========================
    # Context Creation
    # =========================

    context_chunks = []

    for chunk, score in reranked_chunks:

        context_chunks.append(
            chunk["text"]
        )

    # =========================
    # Prompt
    # =========================

    prompt = build_prompt(
        standalone_question,
        context_chunks
    )

    # =========================
    # Gemini
    # =========================

    print("[GENERATION] Generating answer with Gemini")
    generation_start = time.time()
    if context_chunks:
        answer = generate_answer(
            prompt
        )
    else:
        answer = NO_ANSWER
    generation_end = time.time()
    generation_time = generation_end - generation_start

    # =========================
    # Sources
    # =========================

    sources = []

    # Passages that did not answer the question are not sources
    if answer and answer.strip() == NO_ANSWER:
        reranked_chunks = []

    for chunk, score in reranked_chunks:

        sources.append(
            {
                "pdf": chunk["source"],
                "chunk": chunk["chunk_id"],
                "page": chunk.get("page_number"),
                "score": round(
                    score,
                    4
                ),
                "preview": chunk["text"][:300],
                "text": chunk["text"]  # Full chunk text for expandable viewer
            }
        )

    # =========================
    # Confidence Score
    # =========================

    if reranked_chunks:
        # Calculate confidence as average of top reranker scores
        scores = [score for chunk, score in reranked_chunks]
        confidence = round(sum(scores) / len(scores), 4)
    else:
        confidence = 0.0

    # Calculate total time
    total_time = retrieval_time + generation_time

    return answer, sources, confidence, {
        "retrieval_time": round(retrieval_time, 3),
        "generation_time": round(generation_time, 3),
        "total_time": round(total_time, 3)
    }
