from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass
from hashlib import md5
from typing import Any

from app.data.db import SCHEMA_PATH, get_connection, init_database
from app.data.poi_loader import get_pois_by_city
from app.rag.vector_store import is_vector_enabled, search_vectors, upsert_chunks


@dataclass
class RagChunkResult:
    chunk_id: str
    document_id: str
    city_code: str
    title: str
    content: str
    score: float
    metadata: dict[str, Any]


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip())


def _chunk_text(text: str, chunk_size: int = 220, overlap: int = 40) -> list[str]:
    normalized = _normalize_text(text)
    if not normalized:
        return []

    chunks: list[str] = []
    start = 0
    while start < len(normalized):
        end = min(len(normalized), start + chunk_size)
        chunks.append(normalized[start:end])
        if end >= len(normalized):
            break
        start = max(start + 1, end - overlap)
    return chunks


def rebuild_rag_from_travel_data() -> dict[str, int]:
    init_database()
    vector_items: list[dict[str, Any]] = []
    with get_connection() as conn:
        city_rows = conn.execute("SELECT * FROM cities ORDER BY name").fetchall()
        poi_rows = conn.execute(
            """
            SELECT p.*, c.name AS city_name, c.code AS city_code_name
            FROM pois p
            JOIN cities c ON c.code = p.city_code
            ORDER BY c.name, p.name
            """
        ).fetchall()
        tag_rows = conn.execute("SELECT poi_id, tag FROM poi_tags ORDER BY poi_id, tag").fetchall()

        _reset_rag_storage(conn)

        tag_map: dict[str, list[str]] = {}
        for row in tag_rows:
            tag_map.setdefault(row["poi_id"], []).append(row["tag"])

        document_count = 0
        chunk_count = 0

        for row in city_rows:
            aliases = json.loads(row["aliases"])
            content = (
                f"{row['name']}，位于{row['province']}，城市级别{row['city_tier']}。"
                f" 常见别名：{'、'.join(aliases) if aliases else '无'}。"
                f" 热门城市：{'是' if row['is_popular'] else '否'}。"
            )
            document_count += _upsert_document_with_chunks(
                conn=conn,
                source_type="city",
                source_id=row["code"],
                city_code=row["code"],
                title=row["name"],
                content=content,
                metadata={
                    "province": row["province"],
                    "city_tier": row["city_tier"],
                    "aliases": aliases,
                    "is_popular": bool(row["is_popular"]),
                },
                vector_items=vector_items,
            )
            chunk_count += _count_chunks_for_source(content)

        for row in poi_rows:
            tags = tag_map.get(row["id"], [])
            closed_days = json.loads(row["closed_days"])
            content = (
                f"{row['name']}，位于{row['city_name']}，分类是{row['category']}。"
                f" 描述：{row['description'] or '暂无补充描述'}。"
                f" 标签：{'、'.join(tags) if tags else '无'}。"
                f" 门票{row['ticket_price']}元，学生票{row['student_ticket']}元。"
                f" 建议停留{row['duration_minutes']}分钟，开放时间{row['open_time']}-{row['close_time']}。"
                f" 拍照分{row['photo_score']}，体力消耗{row['stamina_cost']}。"
                f" 闭馆日：{'、'.join(map(str, closed_days)) if closed_days else '无'}。"
            )
            document_count += _upsert_document_with_chunks(
                conn=conn,
                source_type="poi",
                source_id=row["id"],
                city_code=row["city_code"],
                title=row["name"],
                content=content,
                metadata={
                    "category": row["category"],
                    "city_name": row["city_name"],
                    "tags": tags,
                    "ticket_price": row["ticket_price"],
                    "student_ticket": row["student_ticket"],
                    "duration_minutes": row["duration_minutes"],
                    "open_time": row["open_time"],
                    "close_time": row["close_time"],
                    "closed_days": closed_days,
                    "photo_score": row["photo_score"],
                    "stamina_cost": row["stamina_cost"],
                    "source": row["source"],
                },
                vector_items=vector_items,
            )
            chunk_count += _count_chunks_for_source(content)

        conn.commit()
    if is_vector_enabled():
        upsert_chunks(vector_items)
    return {"documents": document_count, "chunks": chunk_count}


def _reset_rag_storage(conn) -> None:
    try:
        conn.execute("DELETE FROM rag_chunks")
        conn.execute("DELETE FROM rag_documents")
        conn.execute("INSERT INTO rag_chunks_fts(rag_chunks_fts) VALUES ('delete-all')")
        return
    except sqlite3.OperationalError:
        pass

    conn.executescript(
        """
        DROP TRIGGER IF EXISTS rag_chunks_ai;
        DROP TRIGGER IF EXISTS rag_chunks_ad;
        DROP TRIGGER IF EXISTS rag_chunks_au;
        DROP TABLE IF EXISTS rag_chunks_fts;
        DROP TABLE IF EXISTS rag_chunks;
        DROP TABLE IF EXISTS rag_documents;
        """
    )
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))


def _count_chunks_for_source(content: str) -> int:
    return len(_chunk_text(content))


def _upsert_document_with_chunks(
    conn,
    source_type: str,
    source_id: str,
    city_code: str,
    title: str,
    content: str,
    metadata: dict[str, Any],
    vector_items: list[dict[str, Any]] | None = None,
) -> int:
    document_id = f"{source_type}:{source_id}"
    conn.execute(
        """
        INSERT INTO rag_documents (id, source_type, source_id, city_code, title, content, metadata)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            document_id,
            source_type,
            source_id,
            city_code,
            title,
            content,
            json.dumps(metadata, ensure_ascii=False),
        ),
    )

    for index, chunk in enumerate(_chunk_text(content)):
        chunk_id = md5(f"{document_id}:{index}:{chunk}".encode("utf-8")).hexdigest()
        searchable_text = f"{title} {chunk} {json.dumps(metadata, ensure_ascii=False)}"
        conn.execute(
            """
            INSERT INTO rag_chunks (
                id, document_id, chunk_index, city_code, title, content, searchable_text, metadata
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                chunk_id,
                document_id,
                index,
                city_code,
                title,
                chunk,
                searchable_text,
                json.dumps(metadata, ensure_ascii=False),
            ),
        )
        if vector_items is not None:
            vector_items.append(
                {
                    "chunk_id": chunk_id,
                    "document_id": document_id,
                    "city_code": city_code,
                    "title": title,
                    "content": chunk,
                    "payload": {"metadata": metadata},
                }
            )
    return 1


def search_rag(
    query: str,
    city_code: str | None = None,
    limit: int = 5,
) -> list[RagChunkResult]:
    init_database()
    query = _normalize_text(query)
    if not query:
        return []
    explicit_results = _exact_poi_title_matches(query, city_code=city_code, limit=limit)
    fts_query = _build_fts_query(query)

    if city_code:
        sql = """
        SELECT
            c.id AS chunk_id,
            c.document_id,
            c.city_code,
            c.title,
            c.content,
            c.metadata,
            bm25(rag_chunks_fts) AS score
        FROM rag_chunks_fts
        JOIN rag_chunks c ON rag_chunks_fts.rowid = c.rowid
        WHERE c.city_code = ?
          AND rag_chunks_fts MATCH ?
        ORDER BY score
        LIMIT ?
        """
        params = [city_code, fts_query, limit]
    else:
        sql = """
        SELECT
            c.id AS chunk_id,
            c.document_id,
            c.city_code,
            c.title,
            c.content,
            c.metadata,
            bm25(rag_chunks_fts) AS score
        FROM rag_chunks_fts
        JOIN rag_chunks c ON rag_chunks_fts.rowid = c.rowid
        WHERE rag_chunks_fts MATCH ?
        ORDER BY score
        LIMIT ?
        """
        params = [fts_query, limit]

    with get_connection() as conn:
        rows = []
        if fts_query:
            try:
                rows = conn.execute(sql, params).fetchall()
            except sqlite3.OperationalError:
                rows = []
        if not rows:
            rows = _fallback_keyword_search(conn, query=query, city_code=city_code, limit=limit)

    keyword_results: list[RagChunkResult] = []
    for row in rows:
        keyword_results.append(
            RagChunkResult(
                chunk_id=row["chunk_id"],
                document_id=row["document_id"],
                city_code=row["city_code"],
                title=row["title"],
                content=row["content"],
                score=float(row["score"]),
                metadata=json.loads(row["metadata"]),
            )
        )
    keyword_results = _prepend_unique(explicit_results, keyword_results, limit=limit)
    if not is_vector_enabled():
        return keyword_results

    vector_rows = search_vectors(query, city_code=city_code, limit=limit)
    vector_results = [
        RagChunkResult(
            chunk_id=item["chunk_id"],
            document_id=item["document_id"],
            city_code=item["city_code"],
            title=item["title"],
            content=item["content"],
            score=float(item["score"]),
            metadata=item["metadata"] if isinstance(item["metadata"], dict) else {},
        )
        for item in vector_rows
    ]
    vector_results = _prepend_unique(explicit_results, vector_results, limit=limit)
    return _merge_hybrid_results(keyword_results, vector_results, limit=limit)


def _merge_hybrid_results(
    keyword_results: list[RagChunkResult],
    vector_results: list[RagChunkResult],
    limit: int,
) -> list[RagChunkResult]:
    merged: dict[str, dict[str, Any]] = {}

    for rank, item in enumerate(keyword_results):
        merged[item.chunk_id] = {
            "item": item,
            "keyword_rank": rank,
            "vector_rank": None,
        }

    for rank, item in enumerate(vector_results):
        current = merged.get(item.chunk_id)
        if current is None:
            merged[item.chunk_id] = {
                "item": item,
                "keyword_rank": None,
                "vector_rank": rank,
            }
        else:
            current["vector_rank"] = rank

    ordered = sorted(
        merged.values(),
        key=lambda row: (
            row["keyword_rank"] is None,
            row["keyword_rank"] if row["keyword_rank"] is not None else 9999,
            row["vector_rank"] if row["vector_rank"] is not None else 9999,
        ),
    )
    return [row["item"] for row in ordered[:limit]]


def _prepend_unique(
    preferred: list[RagChunkResult],
    existing: list[RagChunkResult],
    limit: int,
) -> list[RagChunkResult]:
    merged: list[RagChunkResult] = []
    seen: set[str] = set()
    for item in preferred + existing:
        if item.chunk_id in seen:
            continue
        merged.append(item)
        seen.add(item.chunk_id)
        if len(merged) >= limit:
            break
    return merged


def _exact_poi_title_matches(query: str, city_code: str | None, limit: int) -> list[RagChunkResult]:
    city_name = _city_name_from_code(city_code) or "武汉"
    try:
        pois = get_pois_by_city(city_name)
    except Exception:
        return []

    matched_names = [poi.name for poi in pois if poi.name in query]
    if not matched_names:
        return []

    placeholders = ",".join("?" for _ in matched_names)
    sql = f"""
        SELECT
            id AS chunk_id,
            document_id,
            city_code,
            title,
            content,
            metadata,
            -999.0 AS score
        FROM rag_chunks
        WHERE title IN ({placeholders})
        ORDER BY chunk_index
        LIMIT ?
    """
    params: list[Any] = list(matched_names)
    params.append(limit)
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [
        RagChunkResult(
            chunk_id=row["chunk_id"],
            document_id=row["document_id"],
            city_code=row["city_code"],
            title=row["title"],
            content=row["content"],
            score=float(row["score"]),
            metadata=json.loads(row["metadata"]),
        )
        for row in rows
    ]


def _city_name_from_code(city_code: str | None) -> str | None:
    if not city_code:
        return None
    with get_connection() as conn:
        row = conn.execute("SELECT name FROM cities WHERE code = ?", (city_code,)).fetchone()
    return row["name"] if row else None


def _build_fts_query(query: str) -> str:
    keywords = [item for item in re.split(r"[\s,，。；;、（）()]+", query) if item]
    if not keywords:
        return ""
    safe_terms = []
    for keyword in keywords:
        cleaned = keyword.replace('"', "").strip()
        if cleaned:
            safe_terms.append(f'"{cleaned}"')
    return " OR ".join(safe_terms)


def _fallback_keyword_search(conn, query: str, city_code: str | None, limit: int):
    keywords = [item for item in re.split(r"[\s,，。；;、】【]+", query) if item]
    if not keywords:
        return []

    where_clauses = []
    params: list[Any] = []
    if city_code:
        where_clauses.append("city_code = ?")
        params.append(city_code)

    score_terms = []
    match_terms = []
    for keyword in keywords:
        score_terms.append("(CASE WHEN title LIKE ? THEN 4 ELSE 0 END)")
        params.append(f"%{keyword}%")
        score_terms.append("(CASE WHEN content LIKE ? THEN 2 ELSE 0 END)")
        params.append(f"%{keyword}%")
        score_terms.append("(CASE WHEN searchable_text LIKE ? THEN 1 ELSE 0 END)")
        params.append(f"%{keyword}%")
        match_terms.append("searchable_text LIKE ?")
        params.append(f"%{keyword}%")

    where_clauses.append("(" + " OR ".join(match_terms) + ")")
    params.append(limit)

    sql = f"""
        SELECT
            id AS chunk_id,
            document_id,
            city_code,
            title,
            content,
            metadata,
            -({" + ".join(score_terms)}) AS score
        FROM rag_chunks
        WHERE {" AND ".join(where_clauses)}
        ORDER BY score, chunk_index
        LIMIT ?
    """
    return conn.execute(sql, params).fetchall()
