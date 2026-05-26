import faiss
import numpy as np

def store_embeddings(embeddings):
    dim = len(embeddings[0])
    index = faiss.IndexFlatL2(dim)
    index.add(np.array(embeddings))
    return index

def search(query_embedding, index, chunks, k=3):
    D, I = index.search(query_embedding, k)
    return [chunks[i] for i in I[0]]