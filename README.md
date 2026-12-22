# Medical Literature Assistant

Ask questions about medical papers and get answers with the PDF and page they came from.

It searches the papers two ways (by meaning and by keyword), reranks the results, and gives only the best
three passages to Gemini, which is told to answer from those passages alone.

> A student project for exploring research papers. It is not medical advice.

## How it works

```
question + chat history
   -> rewrite follow-ups into a standalone question   (Gemini)
   -> expand into several search queries              (Gemini)
   -> search each query with FAISS and BM25           (top 10 from each)
   -> rerank all passages with a cross-encoder        (keep 3)
   -> answer from those passages                      (Gemini 2.5 Flash)
   -> show answer, sources, page numbers and timing
```

| Part | Choice |
| --- | --- |
| PDF text | PyMuPDF, keeping page numbers; reference lists removed |
| Chunks | 800 characters with 200 overlap |
| Embeddings | `BAAI/bge-small-en-v1.5` |
| Search | FAISS (exact L2) and BM25 |
| Reranker | `cross-encoder/ms-marco-MiniLM-L-6-v2` |
| App | Streamlit |
| Database | PostgreSQL with SQLAlchemy |

The app also has accounts with bcrypt-hashed passwords, saved chat history, PDF upload, answer feedback,
and query analytics. Uploaded PDFs are visible only to the user who added them.

## Run it

You need Python, PostgreSQL and a Gemini API key.

```
pip install -r requirements.txt
cp .env.example .env            # add your API key and database URL
python create_tables.py         # create the database tables
python -m src.build_kb          # index the PDFs in data/raw
streamlit run app.py
```

Run the tests with `pytest`. They need no database, API key or model download.

## Known limits

- A newly uploaded PDF becomes searchable after the app restarts, because the index is loaded once at startup.
- Deleting a PDF removes the file, but its text stays searchable until the index is rebuilt.
- Rebuilding the index makes every PDF in `data/raw`, including uploads, visible to all users.
- The confidence score is the average reranker score. It ranks passages and is not a probability.
- Answer quality has not been measured on a labelled question set yet.

## Layout

```
app.py                Streamlit app
src/build_kb.py       builds the search index
src/ingestion/        PDF reading and uploads
src/retrieval/        FAISS, BM25, query rewriting and reranking
src/generation/       prompt and Gemini client
src/pipeline/         the question-to-answer pipeline
src/database/         tables and queries
tests/                unit tests
```
