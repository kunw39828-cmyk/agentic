from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from statistics import mean
from typing import Any

from app.agent.rag_bridge import answer_with_rag, search_knowledge_payload
from app.data.db import init_database


@dataclass
class EvalCase:
    query: str
    expected_document_id: str
    must_contain: list[str]
    forbidden: list[str]


EVAL_CASES: list[EvalCase] = [
    EvalCase(
        query="黄鹤楼学生票多少，开放时间是什么？",
        expected_document_id="poi:wh001",
        must_contain=["17", "08:30", "17:30"],
        forbidden=["15元", "全天开放"],
    ),
    EvalCase(
        query="古德寺门票多少钱，学生票多少钱？",
        expected_document_id="poi:wh009",
        must_contain=["13", "8"],
        forbidden=["免费", "17元"],
    ),
    EvalCase(
        query="湖北省博物馆周一闭馆吗？",
        expected_document_id="poi:wh004",
        must_contain=["周一", "闭馆"],
        forbidden=["每天开放"],
    ),
    EvalCase(
        query="昙华林适合拍照吗，要门票吗？",
        expected_document_id="poi:wh006",
        must_contain=["免费"],
        forbidden=["35元", "收费"],
    ),
    EvalCase(
        query="凌波门几点开门，适合看日落吗？",
        expected_document_id="poi:wh013",
        must_contain=["06:00"],
        forbidden=["09:00", "室内"],
    ),
    EvalCase(
        query="武汉长江大桥要门票吗？",
        expected_document_id="poi:wh008",
        must_contain=["免费"],
        forbidden=["35元", "13元"],
    ),
    EvalCase(
        query="粮道街大概什么时候开门？",
        expected_document_id="poi:wh012",
        must_contain=["07:00"],
        forbidden=["10:00", "全天"],
    ),
    EvalCase(
        query="东湖绿道几点开放，门票多少钱？",
        expected_document_id="poi:wh002",
        must_contain=["06:00", "免费"],
        forbidden=["08:30", "35元"],
    ),
]


def evaluate_case(case: EvalCase, top_k: int) -> dict[str, Any]:
    payload = search_knowledge_payload(case.query, city_name="武汉", limit=top_k)
    results = payload.get("results", [])
    document_ids = [item.get("document_id") for item in results]
    answer = answer_with_rag(case.query, city_name="武汉", limit=top_k) or ""

    top1_hit = int(bool(document_ids) and document_ids[0] == case.expected_document_id)
    topk_hit = int(case.expected_document_id in document_ids)

    must_hit_count = sum(1 for token in case.must_contain if token in answer)
    must_score = must_hit_count / len(case.must_contain) if case.must_contain else 1.0
    forbidden_hit = any(token in answer for token in case.forbidden)
    hallucination = int(forbidden_hit)
    accuracy = int(must_score == 1.0 and not forbidden_hit)

    return {
        "query": case.query,
        "expected_document_id": case.expected_document_id,
        "retrieved_document_ids": document_ids,
        "top1_hit": top1_hit,
        "topk_hit": topk_hit,
        "answer_accuracy": accuracy,
        "hallucination": hallucination,
        "must_score": must_score,
        "answer": answer,
    }


def build_summary(rows: list[dict[str, Any]], top_k: int) -> dict[str, Any]:
    total = len(rows)
    return {
        "cases": total,
        "recall_at_1": round(sum(item["top1_hit"] for item in rows) / total, 4),
        f"recall_at_{top_k}": round(sum(item["topk_hit"] for item in rows) / total, 4),
        "answer_accuracy": round(sum(item["answer_accuracy"] for item in rows) / total, 4),
        "hallucination_rate": round(sum(item["hallucination"] for item in rows) / total, 4),
        "average_must_score": round(mean(item["must_score"] for item in rows), 4),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate local RAG recall and answer accuracy.")
    parser.add_argument("--top-k", type=int, default=3, help="Top K retrieval results to inspect.")
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Output format.",
    )
    args = parser.parse_args()

    init_database()
    rows = [evaluate_case(case, top_k=args.top_k) for case in EVAL_CASES]
    summary = build_summary(rows, top_k=args.top_k)

    if args.format == "json":
        print(json.dumps({"summary": summary, "cases": rows}, ensure_ascii=False, indent=2))
        return

    print("RAG Eval Summary")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("")
    print("Case Details")
    for item in rows:
        print(f"- Query: {item['query']}")
        print(f"  Expected: {item['expected_document_id']}")
        print(f"  Retrieved: {item['retrieved_document_ids']}")
        print(
            "  Scores: "
            f"top1={item['top1_hit']} topk={item['topk_hit']} "
            f"accuracy={item['answer_accuracy']} hallucination={item['hallucination']} "
            f"must_score={item['must_score']}"
        )
        print(f"  Answer: {item['answer']}")


if __name__ == "__main__":
    main()
