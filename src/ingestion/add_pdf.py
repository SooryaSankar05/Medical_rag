from pathlib import Path

import numpy as np

from src.chunking.text_splitter import split_text
from src.embeddings.chunk_embedder import create_chunk_embeddings
from src.ingestion.pdf_loader import extract_text_from_pdf
from src.preprocessing.cleaner import remove_references
from src.retrieval.metadata_store import STORE_LOCK, load_store, save_store


def add_pdf(pdf_path, user_id=None):

    pages = remove_references(extract_text_from_pdf(pdf_path))
    chunks = split_text(pages, Path(pdf_path).name, user_id=user_id)

    if not chunks:
        raise ValueError("No readable text in this PDF")

    embeddings = np.array(create_chunk_embeddings(chunks), dtype=np.float32)

    with STORE_LOCK:
        index, metadata = load_store()

        for chunk in chunks:
            chunk["chunk_id"] += len(metadata)

        index.add(embeddings)
        metadata.extend(chunks)
        save_store(index, metadata)

    print(f"Added {len(chunks)} chunks")
