"""Tests that need no database, API key or model download."""
from src.auth.security import hash_password, verify_password
from src.chunking.text_splitter import split_text
from src.preprocessing.cleaner import remove_references
from src.retrieval.bm25_retriever import build_bm25, search_bm25
from src.retrieval.faiss_store import build_faiss_index, search_faiss


def test_password_hash_accepts_only_the_right_password():
    hashed = hash_password("example-password")
    assert hashed != "example-password"
    assert verify_password("example-password", hashed)
    assert not verify_password("wrong", hashed)


def test_references_and_later_pages_are_dropped():
    pages = [
        {"page_number": 1, "text": "Metformin lowers glucose."},
        {"page_number": 2, "text": "Conclusion. References 1. Smith"},
        {"page_number": 3, "text": "2. Jones"},
    ]
    kept = remove_references(pages)
    assert [p["page_number"] for p in kept] == [1, 2]
    assert kept[1]["text"] == "Conclusion. "


def test_chunks_keep_page_source_and_owner():
    pages = [
        {"page_number": 1, "text": "alpha " * 200},
        {"page_number": 2, "text": "beta " * 200},
    ]
    chunks = split_text(pages, "paper.pdf", start_chunk_id=5, user_id=7)
    assert chunks[0]["page_number"] == 1
    assert chunks[-1]["page_number"] == 2
    assert [c["chunk_id"] for c in chunks] == list(range(5, 5 + len(chunks)))
    assert {(c["source"], c["user_id"]) for c in chunks} == {("paper.pdf", 7)}


def test_bm25_ranks_the_matching_chunk_first():
    docs = ["insulin therapy dosing", "metformin and lactic acidosis", "diet and exercise"]
    bm25 = build_bm25([{"text": d} for d in docs])
    assert search_bm25(bm25, "What is metformin?", top_k=1) == [1]


def test_faiss_returns_the_nearest_vector():
    index = build_faiss_index([[0.0, 0.0], [1.0, 1.0], [5.0, 5.0]])
    _, indices = search_faiss(index, [0.9, 0.9], top_k=1)
    assert indices[0][0] == 1
