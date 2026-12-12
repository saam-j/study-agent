"""Tests for the Ollama client using a MOCKED HTTP transport (no real Ollama involved)."""
import httpx
import pytest

from app.services import embeddings as emb_mod
from app.services.embeddings import EmbeddingError, OllamaEmbeddingProvider


def provider(handler, dim=4, batch=2, retries=3):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return OllamaEmbeddingProvider("http://x", "nomic-embed-text", dim, batch, retries, 5.0, client=client)


def test_batches_inputs_and_preserves_order():
    calls = []
    def handler(req):
        import json
        inputs = json.loads(req.content)["input"]
        calls.append(len(inputs))
        return httpx.Response(200, json={"embeddings": [[float(len(t))] * 4 for t in inputs]})
    out = provider(handler).embed(["a", "bb", "ccc", "dddd", "eeeee"])
    assert calls == [2, 2, 1]
    assert [v[0] for v in out] == [1.0, 2.0, 3.0, 4.0, 5.0]


def test_dimension_mismatch_is_rejected_without_retry():
    n = {"c": 0}
    def handler(req):
        n["c"] += 1
        return httpx.Response(200, json={"embeddings": [[0.1, 0.2]]})
    with pytest.raises(EmbeddingError, match="dimension 2"):
        provider(handler).embed(["a"])
    assert n["c"] == 1


def test_retries_transient_failure_then_succeeds(monkeypatch):
    monkeypatch.setattr(emb_mod.time, "sleep", lambda s: None)
    n = {"c": 0}
    def handler(req):
        n["c"] += 1
        if n["c"] < 3:
            return httpx.Response(503)
        return httpx.Response(200, json={"embeddings": [[0.0] * 4]})
    assert len(provider(handler).embed(["a"])) == 1 and n["c"] == 3


def test_gives_up_after_max_retries(monkeypatch):
    monkeypatch.setattr(emb_mod.time, "sleep", lambda s: None)
    def handler(req):
        raise httpx.ConnectError("refused")
    with pytest.raises(EmbeddingError, match="unavailable"):
        provider(handler).embed(["a"])


def test_missing_model_gives_actionable_error():
    with pytest.raises(EmbeddingError, match="ollama pull nomic-embed-text"):
        provider(lambda req: httpx.Response(404)).embed(["a"])
