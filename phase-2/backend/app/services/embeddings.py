"""Provider-independent embedding interface with an Ollama implementation."""
from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class EmbeddingError(Exception):
    """Embedding generation failed (provider down, bad response, wrong dimension...)."""


class EmbeddingProvider(ABC):
    dimension: int

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one vector per input text, in order."""

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]


class OllamaEmbeddingProvider(EmbeddingProvider):
    def __init__(self, base_url: str, model: str, dimension: int, batch_size: int,
                 max_retries: int, timeout: float, client: httpx.Client | None = None):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.dimension = dimension
        self.batch_size = batch_size
        self.max_retries = max_retries
        self._client = client or httpx.Client(timeout=timeout)

    def _embed_batch(self, batch: list[str]) -> list[list[float]]:
        last: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                r = self._client.post(f"{self.base_url}/api/embed", json={"model": self.model, "input": batch})
                if r.status_code == 404:
                    raise EmbeddingError(f"Model '{self.model}' not found in Ollama. Run: ollama pull {self.model}")
                r.raise_for_status()
                vectors = r.json().get("embeddings")
                if not isinstance(vectors, list) or len(vectors) != len(batch):
                    raise EmbeddingError("Ollama returned an unexpected number of embeddings")
                for v in vectors:
                    if len(v) != self.dimension:
                        raise EmbeddingError(
                            f"Embedding dimension {len(v)} does not match configured {self.dimension}"
                        )
                return vectors
            except EmbeddingError:
                raise  # not retryable
            except (httpx.HTTPError, ValueError) as exc:
                last = exc
                logger.warning("Ollama embed attempt %d/%d failed: %s", attempt, self.max_retries, exc)
                if attempt < self.max_retries:
                    time.sleep(min(2 ** (attempt - 1), 8))
        raise EmbeddingError(f"Ollama is unavailable at {self.base_url}. Is it running? ({last})")

    def embed(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), self.batch_size):
            out.extend(self._embed_batch(texts[i : i + self.batch_size]))
        return out


def get_embedding_provider() -> EmbeddingProvider:
    s = get_settings()
    return OllamaEmbeddingProvider(
        base_url=s.ollama_base_url, model=s.embedding_model, dimension=s.embedding_dim,
        batch_size=s.embedding_batch_size, max_retries=s.embedding_max_retries,
        timeout=s.ollama_timeout_seconds,
    )
