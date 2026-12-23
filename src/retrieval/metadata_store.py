import os
import pickle
import threading
from pathlib import Path

from src.retrieval.faiss_store import load_index, save_index

INDEX_PATH = Path("data/vector_store/medical_index.faiss")
METADATA_PATH = Path("data/vector_store/metadata.pkl")

# shortcut: guards one process only, use a file lock if the app runs in several
STORE_LOCK = threading.Lock()


def save_store(index, metadata):
    """Write both files in full before replacing either. Hold STORE_LOCK."""
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    index_tmp = f"{INDEX_PATH}.tmp"
    metadata_tmp = f"{METADATA_PATH}.tmp"

    save_index(index, index_tmp)
    with open(metadata_tmp, "wb") as f:
        pickle.dump(metadata, f)

    os.replace(index_tmp, INDEX_PATH)
    os.replace(metadata_tmp, METADATA_PATH)


def load_store():
    """Return (index, metadata). Hold STORE_LOCK."""
    index = load_index(str(INDEX_PATH))
    with open(METADATA_PATH, "rb") as f:
        metadata = pickle.load(f)

    if index.ntotal != len(metadata):
        raise RuntimeError(
            "The search index and its text do not match. "
            "Rebuild them with: python -m src.build_kb"
        )

    return index, metadata


def visible_ids(metadata, user_id):
    """Positions of public chunks and the user's own. No user_id means all."""
    return [
        i for i, chunk in enumerate(metadata)
        if user_id is None or chunk.get("user_id") in (None, user_id)
    ]
