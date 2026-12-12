"""REAL Ollama integration test. Skipped automatically unless Ollama is running with nomic-embed-text.
This is the only test in the suite that exercises a real embedding model."""
import httpx
import pytest

from app.core.config import get_settings
from app.services.embeddings import OllamaEmbeddingProvider


def _ollama_ready() -> bool:
    s = get_settings()
    try:
        tags = httpx.get(f"{s.ollama_base_url}/api/tags", timeout=2).json()
        return any(m["name"].startswith(s.embedding_model) for m in tags.get("models", []))
    except Exception:  # noqa: BLE001
        return False


pytestmark = pytest.mark.skipif(not _ollama_ready(), reason="Ollama / nomic-embed-text not available")


def _provider():
    s = get_settings()
    return OllamaEmbeddingProvider(s.ollama_base_url, s.embedding_model, s.embedding_dim,
                                   s.embedding_batch_size, 2, s.ollama_timeout_seconds)


def _cos(a, b):
    na, nb = sum(x * x for x in a) ** 0.5, sum(x * x for x in b) ** 0.5
    return sum(x * y for x, y in zip(a, b)) / (na * nb)


def test_real_embeddings_have_expected_dimension_and_semantic_meaning():
    p = _provider()
    cat, kitten, tax = p.embed(["A cat sat on the mat.", "A small kitten rests on a rug.", "Corporate income tax filing deadlines."])
    assert len(cat) == get_settings().embedding_dim
    assert _cos(cat, kitten) > _cos(cat, tax)
