"""Tests that need no database server, API key or model download."""
import pytest
from sqlalchemy.orm import Session

from src.auth.security import hash_password, verify_password
from src.chunking.text_splitter import split_text
from src.database.chat_repository import clear_chat, load_chat, save_chat
from src.database.db import engine
from src.database.feedback_repository import save_feedback
from src.database.models import Base
from src.database.user_repository import create_user
from src.preprocessing.cleaner import remove_references
from src.retrieval.bm25_retriever import build_bm25, search_bm25
from src.retrieval.faiss_store import build_faiss_index, search_faiss
from src.retrieval import metadata_store


def test_password_hash_accepts_only_the_right_password():
    hashed = hash_password("example-password")
    assert hashed != "example-password"
    assert verify_password("example-password", hashed)
    assert not verify_password("wrong", hashed)
    assert not verify_password("x" * 80, hashed)


def test_references_and_later_pages_are_dropped():
    pages = [
        {"page_number": 1, "text": "Metformin lowers glucose."},
        {"page_number": 2, "text": "Conclusion.\nReferences\n1. Smith"},
        {"page_number": 3, "text": "2. Jones"},
    ]
    kept = remove_references(pages)
    assert [p["page_number"] for p in kept] == [1, 2]
    assert kept[1]["text"] == "Conclusion.\n"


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


def test_contents_page_does_not_drop_the_paper():
    pages = [
        {"page_number": 1, "text": "Contents\nMethods 2\nReferences 9"},
        {"page_number": 2, "text": "Real findings"},
    ]
    assert remove_references(pages) == pages


def test_pdf_without_text_gives_no_chunks():
    assert split_text([{"page_number": 1, "text": ""}], "scan.pdf") == []


def test_search_never_returns_another_users_chunks():
    metadata = [
        {"text": "metformin private", "user_id": 2},
        {"text": "metformin shared", "user_id": None},
        {"text": "metformin mine", "user_id": 1},
        {"text": "diet", "user_id": 2},
    ]
    allowed = metadata_store.visible_ids(metadata, 1)
    assert allowed == [1, 2]

    index = build_faiss_index([[0.0], [5.0], [6.0], [7.0]])
    _, indices = search_faiss(index, [0.0], top_k=3, allowed=allowed)
    assert list(indices[0]) == [1, 2, -1]
    assert list(search_faiss(index, [0.0], top_k=1, allowed=[])[1][0]) == [-1]

    found = search_bm25(build_bm25(metadata), "metformin", top_k=3, allowed=allowed)
    assert sorted(found) == [1, 2]


def test_store_refuses_index_and_text_that_do_not_match(tmp_path, monkeypatch):
    monkeypatch.setattr(metadata_store, "INDEX_PATH", tmp_path / "i.faiss")
    monkeypatch.setattr(metadata_store, "METADATA_PATH", tmp_path / "m.pkl")
    index = build_faiss_index([[0.0], [1.0]])

    metadata_store.save_store(index, ["a", "b"])
    assert metadata_store.load_store()[1] == ["a", "b"]

    metadata_store.save_store(index, ["a"])
    with pytest.raises(RuntimeError):
        metadata_store.load_store()


def test_chat_loads_oldest_first_and_clears_with_feedback():
    Base.metadata.create_all(engine)
    user = create_user("someone", "example-password")
    first = save_chat(user.id, "first", "answer", [])
    second = save_chat(user.id, "second", "answer", [])

    with Session(engine) as session:
        session.get(type(first), first.id).created_at = second.created_at.replace(year=2000)
        session.commit()

    assert [m["question"] for m in load_chat(user.id)] == ["first", "second"]

    save_feedback(user.id, first.id, True)
    clear_chat(user.id)
    assert load_chat(user.id) == []
