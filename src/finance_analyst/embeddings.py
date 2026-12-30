"""Deterministic offline embeddings (hashed bag-of-words) plus cosine search helpers."""

from __future__ import annotations

import hashlib
import re

import numpy as np

DIM = 256


class HashEmbeddings:
    def _vec(self, text: str) -> list[float]:
        v = np.zeros(DIM)
        for tok in re.findall(r"[a-z0-9]+", text.lower()):
            h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
            v[h % DIM] += 1.0 if (h >> 8) % 2 else -1.0
        n = np.linalg.norm(v)
        return (v / n).tolist() if n else v.tolist()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


def cosine_top_k(query: list[float], vectors: list[list[float]], k: int) -> list[tuple[int, float]]:
    if not vectors:
        return []
    m = np.array(vectors, dtype=float)
    q = np.array(query, dtype=float)
    denom = np.linalg.norm(m, axis=1) * (np.linalg.norm(q) or 1.0)
    denom[denom == 0] = 1.0
    scores = (m @ q) / denom
    order = np.argsort(-scores)[:k]
    return [(int(i), float(scores[i])) for i in order]


def chunk_text(text: str, size: int = 700, overlap: int = 100) -> list[str]:
    text = text.strip()
    if not text:
        return []
    out, i = [], 0
    while i < len(text):
        out.append(text[i : i + size])
        i += size - overlap
    return out
