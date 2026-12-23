import faiss
import numpy as np


def build_faiss_index(embeddings):

    embeddings = np.array(
        embeddings,
        dtype=np.float32
    )

    dimension = embeddings.shape[1]

    index = faiss.IndexFlatL2(dimension)

    index.add(embeddings)

    return index


def save_index(index, path):
    faiss.write_index(index, path)


def load_index(path):
    return faiss.read_index(path)


def search_faiss(index, query_embedding, top_k=3, allowed=None):

    query_embedding = np.array(
        [query_embedding],
        dtype=np.float32
    )

    params = None
    if allowed is not None:
        params = faiss.SearchParameters(
            sel=faiss.IDSelectorBatch(np.array(allowed, dtype=np.int64))
        )

    # Missing results come back as index -1
    distances, indices = index.search(
        query_embedding,
        top_k,
        params=params
    )

    return distances, indices
