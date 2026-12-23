from pathlib import Path

from sqlalchemy.orm import Session

from src.chunking.text_splitter import split_text
from src.database.db import engine
from src.database.models import Document
from src.embeddings.chunk_embedder import create_chunk_embeddings
from src.ingestion.pdf_loader import extract_text_from_pdf
from src.preprocessing.cleaner import remove_references
from src.retrieval.faiss_store import build_faiss_index
from src.retrieval.metadata_store import STORE_LOCK, save_store

with Session(engine) as session:
    uploads = [
        (Path(doc.filepath), doc.user_id)
        for doc in session.query(Document).order_by(Document.id)
    ]

# Older versions saved uploads in data/raw: those stay private too
upload_paths = {path.resolve() for path, _ in uploads}

pdf_files = [
    (path, None)
    for path in sorted(Path("data/raw").glob("*.pdf"))
    if path.resolve() not in upload_paths
] + uploads

print(f"Found {len(pdf_files)} PDFs\n")

all_chunks = []

for pdf, user_id in pdf_files:

    if not pdf.exists():
        print(f"Skipping missing file: {pdf}")
        continue

    print(f"Processing: {pdf.name}")

    pages = remove_references(extract_text_from_pdf(str(pdf)))

    all_chunks.extend(
        split_text(
            pages,
            pdf.name,
            start_chunk_id=len(all_chunks),
            user_id=user_id
        )
    )

print(f"\nTotal Chunks: {len(all_chunks)}")

index = build_faiss_index(create_chunk_embeddings(all_chunks))

with STORE_LOCK:
    save_store(index, all_chunks)

print("\nKnowledge Base Created Successfully")
