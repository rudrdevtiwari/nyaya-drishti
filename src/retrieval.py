import numpy as np
from typing import List, Dict, Any
from rank_bm25 import BM25Okapi

class PrecedentRetriever:
    """
    Precedent retrieval module supporting both Lexical (BM25) and Dense Embedding search
    to retrieve the top-k most relevant historic Indian court judgments.
    """
    def __init__(self, corpus: List[Dict[str, Any]]):
        self.corpus = corpus
        self.corpus_texts = [doc["facts"] for doc in corpus]
        
        # Tokenize corpus for BM25
        tokenized_corpus = [doc.lower().split() for doc in self.corpus_texts]
        self.bm25 = BM25Okapi(tokenized_corpus)
        
        self.embeddings = None
        
    def set_dense_embeddings(self, embeddings: np.ndarray):
        """
        Register precomputed document embeddings (e.g. from InLegalBERT or SentenceTransformers)
        """
        # Normalize for cosine similarity
        norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        self.embeddings = embeddings / norms
        
    def retrieve_bm25(self, query: str, top_k: int = 3) -> List[Dict[str, Any]]:
        query_tokens = query.lower().split()
        scores = self.bm25.get_scores(query_tokens)
        top_indices = np.argsort(scores)[::-1][:top_k]
        
        results = []
        for idx in top_indices:
            item = dict(self.corpus[idx])
            item["score"] = float(scores[idx])
            item["match_type"] = "BM25 (Lexical)"
            results.append(item)
        return results
        
    def retrieve_dense(self, query_vector: np.ndarray, top_k: int = 3) -> List[Dict[str, Any]]:
        if self.embeddings is None:
            raise ValueError("Dense embeddings not initialized. Call set_dense_embeddings first.")
            
        q_norm = np.linalg.norm(query_vector)
        if q_norm > 0:
            query_vector = query_vector / q_norm
            
        scores = np.dot(self.embeddings, query_vector)
        top_indices = np.argsort(scores)[::-1][:top_k]
        
        results = []
        for idx in top_indices:
            item = dict(self.corpus[idx])
            item["score"] = float(scores[idx])
            item["match_type"] = "Dense Cosine"
            results.append(item)
        return results
