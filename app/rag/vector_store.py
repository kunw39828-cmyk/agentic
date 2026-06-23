from __future__ import annotations

import hashlib
import math
import os
from functools import lru_cache
from typing import Any

import httpx

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import torch

torch.set_num_threads(1)
torch.set_num_interop_threads(1)

from app.config import settings


def is_vector_enabled() -> bool:
    return bool(settings.vector_search_enabled and settings.qdrant_url)


def ensure_collection() -> None:
    if not is_vector_enabled():
        return
    with _client() as client:
        response = client.get(f"/collections/{settings.qdrant_collection}")
        if response.status_code == 200:
            current_size = (
                response.json()
                .get("result", {})
                .get("config", {})
                .get("params", {})
                .get("vectors", {})
                .get("size")
            )
            if current_size and int(current_size) != int(settings.embedding_dimension):
                raise RuntimeError(
                    f"Qdrant collection dimension {current_size} does not match EMBEDDING_DIMENSION={settings.embedding_dimension}"
                )
            return
        response = client.put(
            f"/collections/{settings.qdrant_collection}",
            json={
                "vectors": {
                    "size": int(settings.embedding_dimension),
                    "distance": "Cosine",
                }
            },
        )
        response.raise_for_status()


def recreate_collection() -> None:
    if not is_vector_enabled():
        return
    with _client() as client:
        client.delete(f"/collections/{settings.qdrant_collection}")
    ensure_collection()


def embed_text(text: str) -> list[float]:
    if settings.embedding_provider == "bge_m3_local":
        return _embed_with_bge_m3_local(text)
    if settings.embedding_provider == "openai_compatible":
        return _embed_with_openai_compatible(text)
    return _embed_with_local_hash(text)


def _embed_with_local_hash(text: str) -> list[float]:
    text = (text or "").strip()
    dimension = max(8, int(settings.embedding_dimension))
    if not text:
        return [0.0] * dimension

    buckets = [0.0] * dimension
    for token in _char_ngrams(text):
        index = int(hashlib.md5(token.encode("utf-8")).hexdigest(), 16) % dimension
        buckets[index] += 1.0

    norm = math.sqrt(sum(value * value for value in buckets)) or 1.0
    return [value / norm for value in buckets]


def _embed_with_openai_compatible(text: str) -> list[float]:
    text = (text or "").strip()
    if not text:
        return [0.0] * max(8, int(settings.embedding_dimension))
    if not settings.embedding_model:
        raise RuntimeError("EMBEDDING_MODEL is required when EMBEDDING_PROVIDER=openai_compatible")

    base_url = (settings.embedding_api_base or settings.openai_api_base or "").rstrip("/")
    if not base_url:
        raise RuntimeError("EMBEDDING_API_BASE or OPENAI_API_BASE is required for openai_compatible embeddings")
    api_key = settings.embedding_api_key or settings.openai_api_key
    if not api_key:
        raise RuntimeError("EMBEDDING_API_KEY or OPENAI_API_KEY is required for openai_compatible embeddings")

    payload = {
        "model": settings.embedding_model,
        "input": text,
    }
    with httpx.Client(
        base_url=base_url,
        headers={"Authorization": f"Bearer {api_key}"},
        timeout=30.0,
    ) as client:
        response = client.post("/embeddings", json=payload)
        response.raise_for_status()
        data = response.json().get("data", [])
    if not data:
        raise RuntimeError("Embedding API returned no data")
    vector = data[0].get("embedding")
    if not isinstance(vector, list) or not vector:
        raise RuntimeError("Embedding API returned invalid embedding vector")
    if len(vector) != int(settings.embedding_dimension):
        raise RuntimeError(
            f"Embedding dimension mismatch: got {len(vector)}, expected {settings.embedding_dimension}"
        )
    return [float(value) for value in vector]


def _embed_with_bge_m3_local(text: str) -> list[float]:
    text = (text or "").strip()
    if not text:
        return [0.0] * max(8, int(settings.embedding_dimension))
    tokenizer, model, device = _get_bge_m3_components()
    encoded = tokenizer(
        text,
        padding=True,
        truncation=True,
        max_length=8192,
        return_tensors="pt",
    )
    encoded = {key: value.to(device) for key, value in encoded.items()}
    with torch.no_grad():
        outputs = model(**encoded)
        hidden_state = outputs.last_hidden_state
        attention_mask = encoded["attention_mask"].unsqueeze(-1)
        masked_hidden = hidden_state * attention_mask
        summed = masked_hidden.sum(dim=1)
        counts = attention_mask.sum(dim=1).clamp(min=1)
        pooled = summed / counts
        pooled = torch.nn.functional.normalize(pooled, p=2, dim=1)
    vector_list = [float(value) for value in pooled[0].cpu().tolist()]
    if len(vector_list) != int(settings.embedding_dimension):
        raise RuntimeError(
            f"BGE-M3 embedding dimension mismatch: got {len(vector_list)}, expected {settings.embedding_dimension}"
        )
    return vector_list


def upsert_chunks(items: list[dict[str, Any]]) -> None:
    if not is_vector_enabled() or not items:
        return
    ensure_collection()

    points = []
    for item in items:
        payload = dict(item["payload"])
        payload["content"] = item["content"]
        payload["title"] = item["title"]
        payload["document_id"] = item["document_id"]
        payload["chunk_id"] = item["chunk_id"]
        payload["city_code"] = item["city_code"]
        points.append(
            {
                "id": _point_id(item["chunk_id"]),
                "vector": embed_text(item["content"]),
                "payload": payload,
            }
        )

    with _client() as client:
        response = client.put(
            f"/collections/{settings.qdrant_collection}/points",
            json={"points": points},
        )
        response.raise_for_status()


def search_vectors(query: str, city_code: str | None = None, limit: int = 5) -> list[dict[str, Any]]:
    if not is_vector_enabled():
        return []
    ensure_collection()

    body: dict[str, Any] = {
        "vector": embed_text(query),
        "limit": limit,
        "with_payload": True,
    }
    if city_code:
        body["filter"] = {
            "must": [
                {
                    "key": "city_code",
                    "match": {"value": city_code},
                }
            ]
        }

    with _client() as client:
        response = client.post(
            f"/collections/{settings.qdrant_collection}/points/search",
            json=body,
        )
        response.raise_for_status()
        rows = response.json().get("result", [])

    results: list[dict[str, Any]] = []
    for row in rows:
        payload = dict(row.get("payload") or {})
        results.append(
            {
                "chunk_id": payload.get("chunk_id", str(row.get("id"))),
                "document_id": payload.get("document_id", ""),
                "city_code": payload.get("city_code", city_code or ""),
                "title": payload.get("title", ""),
                "content": payload.get("content", ""),
                "metadata": payload.get("metadata", {}),
                "score": float(row.get("score", 0.0)),
            }
        )
    return results


def _client() -> httpx.Client:
    headers = {}
    if settings.qdrant_api_key:
        headers["api-key"] = settings.qdrant_api_key
    return httpx.Client(base_url=settings.qdrant_url, headers=headers, timeout=20.0)


def _char_ngrams(text: str, n: int = 2) -> list[str]:
    compact = "".join(text.split())
    if len(compact) <= n:
        return [compact]
    return [compact[index : index + n] for index in range(len(compact) - n + 1)]


def _point_id(chunk_id: str) -> int:
    return int(hashlib.md5(chunk_id.encode("utf-8")).hexdigest()[:15], 16)


@lru_cache(maxsize=1)
def _get_bge_m3_components():
    try:
        from transformers import AutoModel, AutoTokenizer
    except Exception as exc:  # pragma: no cover
        raise RuntimeError(
            "transformers is required for EMBEDDING_PROVIDER=bge_m3_local"
        ) from exc

    device = settings.embedding_device or "cpu"
    tokenizer = AutoTokenizer.from_pretrained(
        settings.embedding_local_model_path,
        trust_remote_code=True,
        local_files_only=True,
    )
    model = AutoModel.from_pretrained(
        settings.embedding_local_model_path,
        trust_remote_code=True,
        local_files_only=True,
    )
    model.to(device)
    model.eval()
    return tokenizer, model, device
