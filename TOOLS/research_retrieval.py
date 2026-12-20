#!/usr/bin/env python3
"""Deterministic, offline hybrid lexical retrieval for ASTRA research records.

This module is a transparent retrieval baseline, not an embedding model or a
claim of human-level semantic understanding. It combines field-weighted BM25
with explicit source-type and verification-status filters.
"""
import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

TOKEN_RE = re.compile(r"[\w\u0600-\u06FF]+", re.UNICODE)


def tokenize(value):
    text = str(value or "").lower().replace("ي", "ی").replace("ك", "ک")
    return TOKEN_RE.findall(text)


def load_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def source_documents(workspace):
    root = Path(workspace)
    sources = load_json(root / "sources.json", [])
    claims = load_json(root / "claims.json", [])
    claim_by_id = {c.get("claim_id"): c for c in claims}
    docs = []
    for source in sources:
        linked = []
        for claim_id in source.get("claims_supported", []):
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
    lengths = [sum(len(v) for v in d["fields"].values()) for d in documents]
    avgdl = sum(lengths) / len(lengths) if lengths else 0.0
    df = Counter()
    for doc in documents:
        present = set(t for values in doc["fields"].values() for t in values)
        df.update(present)
    n = len(documents)
    results = []
    weights = {"title": 3.0, "authors": 1.0, "methods": 1.5, "limitations": 1.0, "claims": 2.5}
    for index, doc in enumerate(documents):
        score = 0.0
        matched = set()
        dl = lengths[index]
        for field, terms in doc["fields"].items():
            counts = Counter(terms)
            field_len = len(terms)
            for term in query_terms:
                freq = counts[term]
                if not freq:
                    continue
                matched.add(term)
                idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
                norm = freq + k1 * (1 - b + b * (field_len / avgdl if avgdl else 0))
                score += weights[field] * idf * (freq * (k1 + 1)) / norm
        if score > 0:
            results.append((score, index, sorted(matched)))
    return results


def search(workspace, query, limit=10, source_type=None, verification_status=None):
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    if not isinstance(limit, int) or limit < 1 or limit > 100:
        raise ValueError("limit must be between 1 and 100")
    docs = source_documents(workspace)
    if source_type:
        docs = [d for d in docs if d["source"].get("source_type") == source_type]
    if verification_status:
        docs = [d for d in docs if d["source"].get("verification_status") == verification_status]
    terms = list(dict.fromkeys(tokenize(query)))
    if not terms:
        return []
    ranked = bm25(terms, docs)
    ranked.sort(key=lambda item: (-item[0], str(docs[item[1]]["source"].get("source_id", ""))))
    return [
        {
            "score": round(score, 6),
            "matched_terms": matched,
            "source": docs[index]["source"],
        }
        for score, index, matched in ranked[:limit]
    ]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Search ASTRA research evidence records (offline BM25).")
    parser.add_argument("--workspace", default="./astra_workspace")
    parser.add_argument("--query", required=True)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--source-type")
    parser.add_argument("--verification-status")
    args = parser.parse_args(argv)
    try:
        results = search(args.workspace, args.query, args.limit, args.source_type, args.verification_status)
        print(json.dumps({"query": args.query, "count": len(results), "results": results}, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print("error:", exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
