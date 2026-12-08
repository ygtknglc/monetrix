"""Sentence embeddings from a small multilingual model that runs on this machine.

No text leaves the system to be embedded. The model is downloaded once, on first use, into EMBEDDING_CACHE.
"""

import os
import threading
from functools import lru_cache
from typing import Protocol

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"  # Turkish and English
DIMENSIONS = 384


class EmbeddingUnavailable(RuntimeError):
    pass


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class LocalEmbedder:
    def __init__(self, model: str = MODEL, cache_dir: str | None = None):
        self.model_name, self.cache_dir = model, cache_dir
        self._model = None
        self._lock = threading.Lock()

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model = self._load()
        try:
            return [[float(x) for x in vector] for vector in model.embed(texts, batch_size=32)]
        except Exception as error:  # onnxruntime raises its own types
            raise EmbeddingUnavailable("Embedding failed") from error

    def _load(self):
        with self._lock:
            if self._model is None:
                try:
                    from fastembed import TextEmbedding

                    self._model = TextEmbedding(self.model_name, cache_dir=self.cache_dir)
                except Exception as error:  # missing package, no network on first start, corrupt cache
                    raise EmbeddingUnavailable("The embedding model could not be loaded") from error
            return self._model


@lru_cache
def _shared() -> LocalEmbedder:
    return LocalEmbedder(cache_dir=os.environ.get("EMBEDDING_CACHE"))


def get_embedder() -> Embedder:
    """One model per process: loading it takes seconds and a few hundred MB."""
    return _shared()
