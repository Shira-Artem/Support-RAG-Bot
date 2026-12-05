from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import subprocess
import sys
import threading
import time
from types import ModuleType
from unittest.mock import patch

import pytest

from app import runtime
from app.api import create_app
from app.config import ROOT_DIR, get_settings
from app.embeddings import SentenceTransformerEmbedding
from app.knowledge import Document
from app.retrieval import Retriever
from app.vector_store import QdrantStore


def test_qdrant_mode_defaults_to_legacy_server(monkeypatch):
    monkeypatch.delenv("QDRANT_MODE", raising=False)
    monkeypatch.setenv("QDRANT_URL", "http://qdrant.example:6333")
    settings = get_settings(require_telegram_allowlist=False)
    assert settings.qdrant_mode == "server"
    assert settings.qdrant_url == "http://qdrant.example:6333"


def test_local_path_is_resolved_from_project_root(monkeypatch, tmp_path):
    monkeypatch.setenv("QDRANT_MODE", "local")
    monkeypatch.setenv("QDRANT_LOCAL_PATH", ".local/test-qdrant")
    settings = get_settings(require_telegram_allowlist=False)
    assert settings.qdrant_local_path == (ROOT_DIR / ".local/test-qdrant").resolve()


def test_invalid_mode_is_rejected(monkeypatch):
    monkeypatch.setenv("QDRANT_MODE", "automatic-fallback")
    with pytest.raises(ValueError, match="QDRANT_MODE"):
        get_settings(require_telegram_allowlist=False)


def test_local_path_must_be_directory_but_is_ignored_in_server_mode(monkeypatch, tmp_path):
    non_directory = tmp_path / "not-a-directory"
    non_directory.write_text("x", encoding="utf-8")
    monkeypatch.setenv("QDRANT_LOCAL_PATH", str(non_directory))
    monkeypatch.setenv("QDRANT_MODE", "local")
    with pytest.raises(ValueError, match="must point to a directory"):
        get_settings(require_telegram_allowlist=False)
    monkeypatch.setenv("QDRANT_MODE", "server")
    assert get_settings(require_telegram_allowlist=False).qdrant_mode == "server"


def test_telegram_proxy_is_optional(monkeypatch):
    monkeypatch.setenv("TELEGRAM_PROXY", "http://proxy.example:8080")
    assert get_settings(require_telegram_allowlist=False).telegram_proxy == "http://proxy.example:8080"


def test_local_client_is_reused_and_closed(monkeypatch, tmp_path):
    instances = []

    class FakeClient:
        def __init__(self, **kwargs):
            self.kwargs = kwargs
            self.closed = False
            instances.append(self)

        def close(self):
            self.closed = True

    monkeypatch.setattr(runtime, "QdrantClient", FakeClient)
    monkeypatch.setenv("QDRANT_URL", "http://ignored-qdrant.example:6333")
    settings = get_settings(require_telegram_allowlist=False)
    settings = settings.__class__(**{
        **settings.__dict__, "qdrant_mode": "local", "qdrant_local_path": tmp_path / "index"
    })
    runtime.close_qdrant_clients()
    with ThreadPoolExecutor(max_workers=8) as pool:
        clients = list(pool.map(lambda _: runtime.create_qdrant_client(settings), range(32)))
    first = clients[0]
    assert all(client is first for client in clients)
    assert len(instances) == 1
    assert first.kwargs == {"path": str(tmp_path / "index")}
    runtime.close_qdrant_clients()
    assert first.closed
    assert isinstance(settings.qdrant_local_path, Path)


def test_server_client_preserves_existing_http_configuration(monkeypatch):
    instances = []

    class FakeClient:
        def __init__(self, **kwargs):
            self.kwargs = kwargs
            instances.append(self)

        def close(self):
            pass

    monkeypatch.setattr(runtime, "QdrantClient", FakeClient)
    monkeypatch.setenv("QDRANT_MODE", "server")
    monkeypatch.setenv("QDRANT_URL", "http://qdrant.example:6333")
    runtime.close_qdrant_clients()
    settings = get_settings(require_telegram_allowlist=False)
    client = runtime.create_qdrant_client(settings)
    assert client.kwargs == {"url": "http://qdrant.example:6333", "timeout": 15}
    runtime.close_qdrant_clients()


def test_server_collection_failures_do_not_expose_url_credentials(monkeypatch):
    class FakeClient:
        def __init__(self, **kwargs):
            pass

        def collection_exists(self, _):
            raise RuntimeError("request failed for https://user:private-secret@qdrant.example")

        def close(self):
            pass

    class FixedEmbedding:
        dimension = 3

    monkeypatch.setattr(runtime, "QdrantClient", FakeClient)
    monkeypatch.setattr(runtime, "_embedding", lambda _: FixedEmbedding())
    monkeypatch.setenv("QDRANT_MODE", "server")
    monkeypatch.setenv("QDRANT_URL", "https://user:private-secret@qdrant.example")
    runtime.close_qdrant_clients()
    try:
        with pytest.raises(RuntimeError, match="Cannot check the configured collection") as error:
            runtime.build_store(require_existing=True)
        assert "private-secret" not in str(error.value)
    finally:
        runtime.close_qdrant_clients()


def test_locked_local_storage_has_operator_message(monkeypatch, tmp_path):
    class LockedClient:
        def __init__(self, **kwargs):
            raise RuntimeError("Storage folder is already accessed by another instance")

    monkeypatch.setattr(runtime, "QdrantClient", LockedClient)
    settings = get_settings(require_telegram_allowlist=False)
    settings = settings.__class__(**{
        **settings.__dict__, "qdrant_mode": "local", "qdrant_local_path": tmp_path / "index"
    })
    with pytest.raises(RuntimeError, match="stop the other API or indexer"):
        runtime.create_qdrant_client(settings)


def test_second_process_cannot_open_an_active_local_store(tmp_path):
    from qdrant_client import QdrantClient

    path = tmp_path / "qdrant"
    owner = QdrantClient(path=str(path))
    code = "from qdrant_client import QdrantClient; import sys; QdrantClient(path=sys.argv[1])"
    try:
        result = subprocess.run([sys.executable, "-c", code, str(path)],
                                capture_output=True, text=True, timeout=10)
    finally:
        owner.close()
    assert result.returncode != 0
    assert "already accessed" in result.stderr.lower()


def test_embedding_model_is_initialized_once_under_concurrency(monkeypatch):
    instances = []

    class FakeEmbedding:
        def __init__(self, name):
            self.name = name
            instances.append(self)

    monkeypatch.setattr(runtime, "SentenceTransformerEmbedding", FakeEmbedding)
    runtime._embeddings.pop("test-model", None)
    with ThreadPoolExecutor(max_workers=8) as pool:
        embeddings = list(pool.map(lambda _: runtime._embedding("test-model"), range(32)))
    assert all(embedding is embeddings[0] for embedding in embeddings)
    assert len(instances) == 1
    runtime._embeddings.pop("test-model", None)


def test_shared_embedding_inference_is_serialized(monkeypatch):
    state = {"active": 0, "max_active": 0}
    state_lock = threading.Lock()

    class Encoded:
        def tolist(self):
            return [[1.0, 0.0, 0.0]]

    class FakeModel:
        def __init__(self, _):
            pass

        def encode(self, texts, *, normalize_embeddings):
            assert normalize_embeddings is True
            with state_lock:
                state["active"] += 1
                state["max_active"] = max(state["max_active"], state["active"])
            time.sleep(0.01)
            with state_lock:
                state["active"] -= 1
            return Encoded()

    fake_module = ModuleType("sentence_transformers")
    fake_module.SentenceTransformer = FakeModel
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake_module)
    embedding = SentenceTransformerEmbedding("test-model")
    with ThreadPoolExecutor(max_workers=8) as pool:
        vectors = list(pool.map(lambda _: embedding.embed(["query"]), range(16)))
    assert len(vectors) == 16
    assert state["max_active"] == 1


def test_retriever_instance_is_reused_per_local_configuration(monkeypatch, tmp_path):
    class FixedEmbedding:
        dimension = 3

    embedding = FixedEmbedding()
    monkeypatch.setenv("QDRANT_MODE", "local")
    monkeypatch.setenv("QDRANT_LOCAL_PATH", str(tmp_path / "qdrant"))
    monkeypatch.setenv("QDRANT_COLLECTION", "knowledge")
    monkeypatch.setattr(runtime, "_embedding", lambda _: embedding)
    runtime.close_qdrant_clients()
    first = runtime.build_retriever()
    second = runtime.build_retriever()
    assert first is second
    assert first.store.client is second.store.client
    runtime.close_qdrant_clients()


def test_required_missing_local_collection_is_not_created(monkeypatch, tmp_path):
    class FixedEmbedding:
        dimension = 3

    monkeypatch.setenv("QDRANT_MODE", "local")
    monkeypatch.setenv("QDRANT_LOCAL_PATH", str(tmp_path / "qdrant"))
    monkeypatch.setenv("QDRANT_COLLECTION", "work")
    monkeypatch.setattr(runtime, "_embedding", lambda _: FixedEmbedding())
    runtime.close_qdrant_clients()
    with pytest.raises(RuntimeError, match="Reviewed index missing/empty"):
        runtime.build_store(require_existing=True)
    client = runtime.create_qdrant_client(get_settings(require_telegram_allowlist=False))
    assert not client.collection_exists("work")
    runtime.close_qdrant_clients()


def test_api_lifespan_requires_existing_index_and_closes_owned_resources(monkeypatch):
    calls = []
    marker = object()
    monkeypatch.setattr("app.api.build_retriever", lambda *, require_existing: calls.append(require_existing) or marker)
    app = create_app()
    with patch.object(runtime, "close_qdrant_clients") as close:
        async def run():
            async with app.router.lifespan_context(app):
                assert app.state.retriever is marker
        import asyncio
        asyncio.run(run())
        close.assert_called_once_with()
    assert calls == [True]


def test_api_does_not_close_injected_retriever_resources(monkeypatch):
    app = create_app(retriever=object())
    with patch.object(runtime, "close_qdrant_clients") as close:
        async def run():
            async with app.router.lifespan_context(app):
                pass
        import asyncio
        asyncio.run(run())
        close.assert_not_called()


def test_support_gateway_runtime_initializes_once_under_concurrency(tmp_path):
    from app.support_api import SupportGateway

    built = []
    gateway = SupportGateway(tmp_path / "state.sqlite3",
                             lambda store: built.append(object()) or built[-1])
    with ThreadPoolExecutor(max_workers=8) as pool:
        runtimes = list(pool.map(lambda _: gateway._get_runtime(), range(32)))
    assert len(built) == 1
    assert all(runtime is built[0] for runtime in runtimes)


def test_real_local_store_indexes_reuses_and_persists(tmp_path):
    from qdrant_client import QdrantClient

    class FixedEmbedding:
        dimension = 3

        def embed(self, texts):
            return [[1.0, 0.0, 0.0] for _ in texts]

    document = Document(
        document_id="stable-document", title="Manual", category="support", manufacturer=None,
        model=None, version=None, source_url=None, source_type="manual", published_at=None,
        verified_at="2026-01-01", collected_at=None, status="approved", content_hash="stable-hash",
        source="manual.txt", pages=[(None, "A short approved support manual.")],
    )
    draft = Document(
        document_id="draft-document", title="Draft", category="support", manufacturer=None,
        model=None, version=None, source_url=None, source_type="manual", published_at=None,
        verified_at=None, collected_at=None, status="draft", content_hash="draft-hash",
        source="draft.txt", pages=[(None, "Unapproved draft content.")],
    )
    path = tmp_path / "qdrant"
    client = QdrantClient(path=str(path))
    store = QdrantStore(client, FixedEmbedding(), "knowledge")
    assert store.index([document, draft]) == {"indexed": 2, "unchanged": 0, "removed": 0}
    assert store.index([document, draft]) == {"indexed": 0, "unchanged": 2, "removed": 0}
    assert len(store.semantic("manual", 3)) == 2
    assert {hit.metadata["status"] for hit in Retriever(store).search("manual", 3)} == {"approved"}
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: len(store.semantic("manual", 3)), range(16)))
    assert results == [2] * 16
    changed = replace(document, title="Updated manual", content_hash="updated-hash",
                      pages=[(None, "Updated approved support manual.")])
    assert store.index([changed, draft], remove_missing=True) == {"indexed": 1, "unchanged": 1, "removed": 0}
    assert store.index([changed], remove_missing=True) == {"indexed": 0, "unchanged": 1, "removed": 1}
    client.close()

    reopened = QdrantClient(path=str(path))
    assert reopened.get_collection("knowledge").points_count == 1
    reopened.close()


def test_local_readiness_reuses_open_client_and_checks_dimension(monkeypatch, tmp_path):
    class FixedEmbedding:
        dimension = 3

        def embed(self, texts):
            return [[1.0, 0.0, 0.0] for _ in texts]

    monkeypatch.setenv("QDRANT_MODE", "local")
    monkeypatch.setenv("QDRANT_LOCAL_PATH", str(tmp_path / "qdrant"))
    monkeypatch.setenv("QDRANT_COLLECTION", "knowledge")
    monkeypatch.setattr(runtime, "_embedding", lambda _: FixedEmbedding())
    runtime.close_qdrant_clients()
    settings = get_settings(require_telegram_allowlist=False)
    client = runtime.create_qdrant_client(settings)
    store = QdrantStore(client, FixedEmbedding(), "knowledge")
    document = Document(
        document_id="ready-document", title="Manual", category="support", manufacturer=None,
        model=None, version=None, source_url=None, source_type="manual", published_at=None,
        verified_at="2026-01-01", collected_at=None, status="approved", content_hash="ready-hash",
        source="manual.txt", pages=[(None, "Approved indexed content.")],
    )
    store.index([document])

    assert runtime.validate_collection(settings=settings).points_count == 1
    assert runtime.create_qdrant_client(settings) is client
    monkeypatch.setattr(runtime, "_embedding", lambda _: type("WrongEmbedding", (), {"dimension": 4})())
    with pytest.raises(RuntimeError, match="differs from embedding dimension"):
        runtime.validate_collection(settings=settings)
    runtime.close_qdrant_clients()
