#!/usr/bin/env python3
"""Deterministic, offline BM25 retrieval for ASTRA research records.

This is weighted lexical retrieval, not an embedding model or semantic
reasoning system. Field length normalization is computed independently.
"""
import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

TOKEN_RE = re.compile(r"[\w\u0600-\u06FF]+", re.UNICODE)
FIELD_WEIGHTS = {
    "title": 3.0,
    "authors": 1.0,
    "methods": 1.5,
    "limitations": 1.0,
    "claims": 2.5,
}


def tokenize(value):
    text = str(value or "").lower().replace("ي", "ی").replace("ك", "ک")
    return TOKEN_RE.findall(text)


def load_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def source_documents(workspace):
    root = Path(workspace)
    sources = load_json(root / "sources.json", [])
    claims = load_json(root / "claims.json", [])
    if not isinstance(sources, list):
        raise ValueError("sources.json must contain a JSON array")
    if not isinstance(claims, list):
        raise ValueError("claims.json must contain a JSON array")

    claim_by_id = {}
    for index, claim in enumerate(claims):
        if not isinstance(claim, dict):
            raise ValueError(f"claims.json record {index} must be an object")
        claim_id = claim.get("claim_id")
        if claim_id is not None:
            if not isinstance(claim_id, str):
                raise ValueError(f"claims.json record {index} has a non-string claim_id")
            claim_by_id[claim_id] = claim

    docs = []
    for index, source in enumerate(sources):
        if not isinstance(source, dict):
            raise ValueError(f"sources.json record {index} must be an object")
        claim_ids = source.get("claims_supported", [])
        if claim_ids is None:
            claim_ids = []
        if not isinstance(claim_ids, list):
            raise ValueError(f"source record {index} claims_supported must be a list")

        linked = []
        for claim_id in claim_ids:
            if not isinstance(claim_id, str):
                raise ValueError(f"source record {index} contains a non-string claim reference")
            claim = claim_by_id.get(claim_id)
            if claim:
                linked.append(str(claim.get("statement", "")))
                linked.append(str(claim.get("rationale", "")))
        docs.append({
            "source": source,
            "fields": {
                "title": tokenize(source.get("title", "")),
                "authors": tokenize(source.get("authors_or_institution", "")),
                "methods": tokenize(source.get("methods", "")),
                "limitations": tokenize(source.get("limitations", "")),
                "claims": tokenize(" ".join(linked)),
            },
        })
    return docs


def bm25(query_terms, documents, k1=1.5, b=0.75):
    if not isinstance(k1, (int, float)) or not math.isfinite(k1) or k1 <= 0:
        raise ValueError("k1 must be a finite number greater than zero")
    if not isinstance(b, (int, float)) or not math.isfinite(b) or not 0 <= b <= 1:
        raise ValueError("b must be between zero and one")
    if not documents:
        return []

    field_avg_lengths = {
        field: sum(len(doc["fields"].get(field, [])) for doc in documents) / len(documents)
        for field in FIELD_WEIGHTS
    }

    document_frequency = Counter()
    for doc in documents:
        present = set()
        for values in doc["fields"].values():
            present.update(values)
        document_frequency.update(present)

    document_count = len(documents)
    results = []
    for index, doc in enumerate(documents):
        score = 0.0
        matched = set()
        for field, weight in FIELD_WEIGHTS.items():
            terms = doc["fields"].get(field, [])
            if not terms:
                continue
            counts = Counter(terms)
            field_length = len(terms)
            average_length = field_avg_lengths[field]
            for term in query_terms:
                frequency = counts[term]
                if not frequency:
                    continue
                matched.add(term)
                df = document_frequency[term]
                inverse_document_frequency = math.log(
                    1 + (document_count - df + 0.5) / (df + 0.5)
                )
                length_ratio = field_length / average_length if average_length else 0.0
                denominator = frequency + k1 * (1 - b + b * length_ratio)
                score += (
                    weight
                    * inverse_document_frequency
                    * (frequency * (k1 + 1))
                    / denominator
                )
        if score > 0:
            results.append((score, index, sorted(matched)))
    return results


def search(workspace, query, limit=10, source_type=None, verification_status=None):
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1 or limit > 100:
        raise ValueError("limit must be an integer between 1 and 100")

    docs = source_documents(workspace)
    if source_type:
        docs = [d for d in docs if d["source"].get("source_type") == source_type]
    if verification_status:
        docs = [
            d for d in docs
            if d["source"].get("verification_status") == verification_status
        ]

    terms = list(dict.fromkeys(tokenize(query)))
    if not terms:
        return []
    ranked = bm25(terms, docs)
    ranked.sort(
        key=lambda item: (
            -item[0],
            str(docs[item[1]]["source"].get("source_id", "")),
        )
    )
    return [
        {
            "score": round(score, 6),
            "matched_terms": matched,
            "source": docs[index]["source"],
        }
        for score, index, matched in ranked[:limit]
    ]


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Search ASTRA research evidence records (offline weighted BM25)."
    )
    parser.add_argument("--workspace", default="./astra_workspace")
    parser.add_argument("--query", required=True)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--source-type")
    parser.add_argument("--verification-status")
    args = parser.parse_args(argv)
    try:
        results = search(
            args.workspace,
            args.query,
            args.limit,
            args.source_type,
            args.verification_status,
        )
        print(json.dumps({
            "query": args.query,
            "count": len(results),
            "retrieval_method": "field_weighted_bm25",
            "semantic_embeddings": False,
            "results": results,
        }, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print("error:", exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
