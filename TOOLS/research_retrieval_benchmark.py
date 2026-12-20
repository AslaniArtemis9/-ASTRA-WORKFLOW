#!/usr/bin/env python3
"""Offline, labeled-set evaluation for ASTRA's lexical research retriever.

Metrics evaluate retrieval against an explicitly supplied relevance dataset.
They do not measure scientific truth, source credibility, or semantic reasoning.
"""
import argparse
import json
import math
import sys
from pathlib import Path

if __package__:
    from .research_retrieval import search, source_documents
else:  # Direct script execution places TOOLS/ on sys.path.
    from research_retrieval import search, source_documents


def _validate_k(k):
    if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= 100:
        raise ValueError("k must be an integer between 1 and 100")


def _validate_threshold(value, name):
    if value is not None and (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or not 0 <= value <= 1
    ):
        raise ValueError(f"{name} must be between zero and one")


def validate_dataset(dataset):
    if not isinstance(dataset, dict):
        raise ValueError("benchmark dataset must be a JSON object")
    cases = dataset.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("benchmark dataset must contain a non-empty cases array")

    seen_case_ids = set()
    normalized_cases = []
    for index, case in enumerate(cases):
        if not isinstance(case, dict):
            raise ValueError(f"case {index} must be a JSON object")
        case_id = case.get("case_id", f"case-{index + 1}")
        if not isinstance(case_id, str) or not case_id.strip():
            raise ValueError(f"case {index} has an invalid case_id")
        if case_id in seen_case_ids:
            raise ValueError(f"duplicate case_id: {case_id}")
        seen_case_ids.add(case_id)

        query = case.get("query")
        if not isinstance(query, str) or not query.strip():
            raise ValueError(f"case {case_id} must have a non-empty query")

        relevant = case.get("relevant_source_ids")
        if (
            not isinstance(relevant, list)
            or not relevant
            or any(not isinstance(item, str) or not item.strip() for item in relevant)
        ):
            raise ValueError(f"case {case_id} needs non-empty relevant_source_ids")
        if len(set(relevant)) != len(relevant):
            raise ValueError(f"case {case_id} contains duplicate relevant source IDs")

        for filter_name in ("source_type", "verification_status"):
            filter_value = case.get(filter_name)
            if filter_value is not None and (
                not isinstance(filter_value, str) or not filter_value.strip()
            ):
                raise ValueError(f"case {case_id} has an invalid {filter_name} filter")

        normalized_cases.append({
            "case_id": case_id,
            "query": query,
            "relevant_source_ids": relevant,
            "source_type": case.get("source_type"),
            "verification_status": case.get("verification_status"),
        })
    return normalized_cases


def score_ranking(ranked_source_ids, relevant_source_ids, k):
    _validate_k(k)
    relevant = set(relevant_source_ids)
    if not relevant:
        raise ValueError("relevant_source_ids must not be empty")
    top = list(ranked_source_ids[:k])
    hit_ranks = [rank for rank, source_id in enumerate(top, start=1) if source_id in relevant]
    hit_count = len(hit_ranks)

    average_precision = 0.0
    hits_so_far = 0
    for rank, source_id in enumerate(top, start=1):
        if source_id in relevant:
            hits_so_far += 1
            average_precision += hits_so_far / rank
    average_precision /= min(len(relevant), k)

    return {
        "precision_at_k": hit_count / k,
        "recall_at_k": hit_count / len(relevant),
        "average_precision_at_k": average_precision,
        "reciprocal_rank": 1 / hit_ranks[0] if hit_ranks else 0.0,
        "hit": bool(hit_count),
        "retrieved_count": len(top),
        "relevant_count": len(relevant),
    }


def benchmark(workspace, dataset, k=5):
    _validate_k(k)
    cases = validate_dataset(dataset)
    documents = source_documents(workspace)
    source_by_id = {}
    for doc in documents:
        source_id = doc["source"].get("source_id")
        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError("every source record needs a non-empty string source_id")
        if source_id in source_by_id:
            raise ValueError(f"duplicate source_id in workspace: {source_id}")
        source_by_id[source_id] = doc["source"]

    evaluated = []
    for case in cases:
        relevant = case["relevant_source_ids"]
        missing = [source_id for source_id in relevant if source_id not in source_by_id]
        if missing:
            raise ValueError(
                f"case {case['case_id']} references unknown source IDs: {', '.join(missing)}"
            )
        for source_id in relevant:
            source = source_by_id[source_id]
            if case["source_type"] and source.get("source_type") != case["source_type"]:
                raise ValueError(
                    f"case {case['case_id']} relevance labels conflict with source_type filter"
                )
            if (
                case["verification_status"]
                and source.get("verification_status") != case["verification_status"]
            ):
                raise ValueError(
                    f"case {case['case_id']} relevance labels conflict with verification_status filter"
                )

        found = search(
            workspace,
            case["query"],
            limit=k,
            source_type=case["source_type"],
            verification_status=case["verification_status"],
        )
        ranked_ids = [item["source"].get("source_id") for item in found]
        metrics = score_ranking(ranked_ids, relevant, k)
        evaluated.append({
            "case_id": case["case_id"],
            "query": case["query"],
            "relevant_source_ids": relevant,
            "ranked_source_ids": ranked_ids,
            **metrics,
        })

    count = len(evaluated)
    aggregate = {
        "query_count": count,
        "mean_precision_at_k": sum(x["precision_at_k"] for x in evaluated) / count,
        "mean_recall_at_k": sum(x["recall_at_k"] for x in evaluated) / count,
        "map_at_k": sum(x["average_precision_at_k"] for x in evaluated) / count,
        "mrr": sum(x["reciprocal_rank"] for x in evaluated) / count,
        "hit_rate_at_k": sum(1.0 if x["hit"] else 0.0 for x in evaluated) / count,
    }
    return {
        "benchmark_version": "1.0.0",
        "retrieval_method": "field_weighted_bm25",
        "semantic_embeddings": False,
        "k": k,
        "scope": "offline_labeled_retrieval_evaluation",
        "aggregate": aggregate,
        "cases": evaluated,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Evaluate ASTRA retrieval against a labeled offline benchmark."
    )
    parser.add_argument("--workspace", default="./astra_workspace")
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--min-mrr", type=float)
    parser.add_argument("--min-recall", type=float)
    parser.add_argument("--output")
    args = parser.parse_args(argv)

    try:
        _validate_k(args.k)
        _validate_threshold(args.min_mrr, "min-mrr")
        _validate_threshold(args.min_recall, "min-recall")
        dataset = json.loads(Path(args.dataset).read_text(encoding="utf-8"))
        report = benchmark(args.workspace, dataset, k=args.k)
        rendered = json.dumps(report, ensure_ascii=False, indent=2)
        if args.output:
            output = Path(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(rendered + "\n", encoding="utf-8")
        else:
            print(rendered)

        aggregate = report["aggregate"]
        failed = (
            args.min_mrr is not None and aggregate["mrr"] < args.min_mrr
        ) or (
            args.min_recall is not None
            and aggregate["mean_recall_at_k"] < args.min_recall
        )
        if failed:
            print("error: benchmark did not meet the configured minimum metric.", file=sys.stderr)
            return 1
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print("error:", exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
