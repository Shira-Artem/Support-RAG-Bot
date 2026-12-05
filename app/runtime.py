"""Shared construction for indexer, API, CLI and optional bot integration."""
from __future__ import annotations

import os
import threading
from pathlib import Path

from dotenv import load_dotenv
from qdrant_client import QdrantClient

from app.config import Settings, get_settings
from app.embeddings import SentenceTransformerEmbedding
from app.retrieval import Retriever
from app.vector_store import QdrantStore


load_dotenv(Path(__file__).resolve().parents[1] / ".env")

_resource_lock = threading.RLock()
_clients: dict[tuple, QdrantClient] = {}
_embeddings: dict[str, SentenceTransformerEmbedding] = {}
_retrievers: dict[tuple, Retriever] = {}


def _client_key(settings: Settings) -> tuple:
    if settings.qdrant_mode == "local":
        return ("local", str(settings.qdrant_local_path))
    if settings.qdrant_mode == "server":
        return ("server", settings.qdrant_url)
    raise ValueError(f"Unsupported Qdrant mode: {settings.qdrant_mode}")


def create_qdrant_client(settings: Settings | None = None) -> QdrantClient:
    """Return the process-wide client for the selected Qdrant endpoint."""
    settings = settings or get_settings(require_telegram_allowlist=False)
    key = _client_key(settings)
    with _resource_lock:
        client = _clients.get(key)
        if client is not None:
            return client
        try:
            if settings.qdrant_mode == "local":
                settings.qdrant_local_path.parent.mkdir(parents=True, exist_ok=True)
                client = QdrantClient(path=str(settings.qdrant_local_path))
            elif settings.qdrant_mode == "server":
                client = QdrantClient(url=settings.qdrant_url, timeout=15)
            else:  # Defensive in case Settings was manually constructed.
                raise ValueError(f"Unsupported Qdrant mode: {settings.qdrant_mode}")
        except Exception as exc:
            if settings.qdrant_mode == "local" and ("lock" in str(exc).lower() or "already accessed" in str(exc).lower()):
                raise RuntimeError("Local Qdrant storage is locked; stop the other API or indexer process") from None
            if settings.qdrant_mode == "local" and isinstance(exc, PermissionError):
                raise RuntimeError("Cannot access local Qdrant storage; check directory permissions") from None
            if settings.qdrant_mode == "local":
                raise RuntimeError("Cannot open local Qdrant storage; check its path and data integrity") from None
            raise RuntimeError("Cannot connect to the configured Qdrant server") from None
        _clients[key] = client
        return client


def close_qdrant_clients() -> None:
    with _resource_lock:
        clients = list(_clients.values())
        _clients.clear()
        _retrievers.clear()
        for client in clients:
            client.close()


def _embedding(model: str) -> SentenceTransformerEmbedding:
    with _resource_lock:
        if model not in _embeddings:
            _embeddings[model] = SentenceTransformerEmbedding(model)
        return _embeddings[model]


def validate_collection(*, collection: str | None = None, settings: Settings | None = None):
    settings = settings or get_settings(require_telegram_allowlist=False)
    name = collection or settings.qdrant_collection
    client = create_qdrant_client(settings)
    try:
        exists = client.collection_exists(name)
        info = client.get_collection(name) if exists else None
    except Exception:
        if settings.qdrant_mode == "server":
            raise RuntimeError("Cannot read the configured collection from Qdrant Server") from None
        raise RuntimeError("Cannot read the configured collection from local Qdrant storage") from None
    if not exists:
        raise RuntimeError(f"Configured Qdrant collection {name!r} does not exist")
    if not info.points_count:
        raise RuntimeError(f"Configured Qdrant collection {name!r} is empty")
    vectors = info.config.params.vectors
    size = getattr(vectors, "size", None)
    if size is None and isinstance(vectors, dict) and vectors:
        size = next(iter(vectors.values())).size
    if size is None:
        raise RuntimeError("Configured Qdrant collection has no readable vector size")
    model = os.getenv("EMBEDDING_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
    expected_size = _embedding(model).dimension
    if int(size) != expected_size:
        raise RuntimeError(f"Qdrant vector size {size} differs from embedding dimension {expected_size}")
    if settings.qdrant_mode == "server" and str(info.status).lower() != "green":
        raise RuntimeError("Configured Qdrant collection is not green")
    return info


def build_store(*, demo: bool = False, collection: str | None = None, require_existing: bool = False) -> QdrantStore:
    settings = get_settings(require_telegram_allowlist=False)
    model = os.getenv("EMBEDDING_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
    with _resource_lock:
        embedding = _embedding(model)
        client = create_qdrant_client(settings)
        name = collection or ("knowledge_demo" if demo else settings.qdrant_collection)
        if require_existing:
            try:
                exists = client.collection_exists(name)
                points_count = client.get_collection(name).points_count if exists else 0
            except Exception:
                message = ("Cannot check the configured collection on Qdrant Server" if settings.qdrant_mode == "server"
                           else "Cannot check the configured collection in local Qdrant storage")
                raise RuntimeError(message) from None
            if not exists or not points_count:
                raise RuntimeError('Reviewed index missing/empty; API will not create a collection')
        try:
            return QdrantStore(client, embedding, name)
        except ValueError:
            raise
        except Exception:
            message = ("Cannot initialize the configured collection on Qdrant Server" if settings.qdrant_mode == "server"
                       else "Cannot initialize the configured collection in local Qdrant storage")
            raise RuntimeError(message) from None


def build_retriever(*, demo: bool | None = None, require_existing: bool = False) -> Retriever:
    if demo is None:
        demo = os.getenv("RAG_DEMO_MODE", "0") == "1"
    with _resource_lock:
        settings = get_settings(require_telegram_allowlist=False)
        store = build_store(demo=demo, require_existing=require_existing)
        key = (_client_key(settings), store.collection, bool(demo), id(store.embedding))
        if key not in _retrievers:
            _retrievers[key] = Retriever(store, demo=demo)
        return _retrievers[key]
