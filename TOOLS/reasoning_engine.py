#!/usr/bin/env python3
"""ASTRA Reasoning Engine: transparent, deterministic decision analysis.

This module performs structured multi-criteria decision analysis. Its scores
are decision-support indicators, not probabilities, predictions, or proof.
It deliberately does not attempt to expose or reproduce hidden chain-of-thought.
"""
from __future__ import annotations
import json
import math
from pathlib import Path
from typing import Any

SCALE_MIN = 0.0
SCALE_MAX = 5.0
VALID_DIRECTIONS = {"maximize", "minimize"}
VALID_ASSUMPTION_STATUSES = {"unverified", "supported", "disputed", "rejected"}
VALID_IMPACTS = {"low", "medium", "high"}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def validate_case(case: dict[str, Any]) -> list[str]:
    """Return all detectable structural errors in a decision case."""
    errors: list[str] = []
    if not isinstance(case, dict):
        return ["decision case must be a JSON object"]
    for key in ("case_id", "title", "decision_question", "objective"):
        if not isinstance(case.get(key), str) or not case[key].strip():
            errors.append(f"missing or invalid '{key}'")

    criteria = case.get("criteria")
    if not isinstance(criteria, list) or not criteria:
        errors.append("'criteria' must be a non-empty list")
        criteria = []
    criterion_ids: list[str] = []
    for i, criterion in enumerate(criteria):
        if not isinstance(criterion, dict):
            errors.append(f"criteria[{i}] must be an object")
            continue
        for key in ("id", "name"):
            if not isinstance(criterion.get(key), str) or not criterion[key].strip():
                errors.append(f"criteria[{i}].{key} is required")
        cid = criterion.get("id")
        if isinstance(cid, str) and cid:
            criterion_ids.append(cid)
        weight = criterion.get("weight")
        if not _is_number(weight) or float(weight) < 0:
            errors.append(f"criteria[{i}].weight must be a finite non-negative number")
        if criterion.get("direction", "maximize") not in VALID_DIRECTIONS:
            errors.append(f"criteria[{i}].direction must be maximize or minimize")
    if len(criterion_ids) != len(set(criterion_ids)):
        errors.append("criterion IDs must be unique")
    if criteria and all(isinstance(c, dict) and _is_number(c.get("weight")) for c in criteria):
        if sum(float(c["weight"]) for c in criteria) <= 0:
            errors.append("at least one criterion weight must be greater than zero")

    alternatives = case.get("alternatives")
    if not isinstance(alternatives, list) or len(alternatives) < 2:
        errors.append("'alternatives' must contain at least two options")
        alternatives = []
    alternative_ids: list[str] = []
    expected = set(criterion_ids)
    for i, alternative in enumerate(alternatives):
        if not isinstance(alternative, dict):
            errors.append(f"alternatives[{i}] must be an object")
            continue
        for key in ("id", "name"):
            if not isinstance(alternative.get(key), str) or not alternative[key].strip():
                errors.append(f"alternatives[{i}].{key} is required")
        aid = alternative.get("id")
        if isinstance(aid, str) and aid:
            alternative_ids.append(aid)
        scores = alternative.get("scores")
        if not isinstance(scores, dict):
            errors.append(f"alternatives[{i}].scores must be an object")
            continue
        if expected and set(scores) != expected:
            missing = sorted(expected - set(scores))
            extra = sorted(set(scores) - expected)
            if missing:
                errors.append(f"alternatives[{i}] is missing scores for: {', '.join(missing)}")
            if extra:
                errors.append(f"alternatives[{i}] has unknown score criteria: {', '.join(extra)}")
        for cid, value in scores.items():
            if not _is_number(value) or not SCALE_MIN <= float(value) <= SCALE_MAX:
                errors.append(f"alternatives[{i}].scores[{cid!r}] must be between 0 and 5")
        risks = alternative.get("risks", [])
        if not isinstance(risks, list) or any(not isinstance(item, str) for item in risks):
            errors.append(f"alternatives[{i}].risks must be a list of strings")
        if not isinstance(alternative.get("notes", ""), str):
            errors.append(f"alternatives[{i}].notes must be a string")
    if len(alternative_ids) != len(set(alternative_ids)):
        errors.append("alternative IDs must be unique")

    assumptions = case.get("assumptions", [])
    if not isinstance(assumptions, list):
        errors.append("'assumptions' must be a list")
    else:
        assumption_ids: list[str] = []
        for i, assumption in enumerate(assumptions):
            if not isinstance(assumption, dict):
                errors.append(f"assumptions[{i}] must be an object")
                continue
            for key in ("id", "statement"):
                if not isinstance(assumption.get(key), str) or not assumption[key].strip():
                    errors.append(f"assumptions[{i}].{key} is required")
            if isinstance(assumption.get("id"), str):
                assumption_ids.append(assumption["id"])
            if assumption.get("status", "unverified") not in VALID_ASSUMPTION_STATUSES:
                errors.append(f"assumptions[{i}].status is invalid")
            if assumption.get("impact", "medium") not in VALID_IMPACTS:
                errors.append(f"assumptions[{i}].impact is invalid")
            refs = assumption.get("evidence_refs", [])
            if not isinstance(refs, list) or any(not isinstance(ref, str) for ref in refs):
                errors.append(f"assumptions[{i}].evidence_refs must be a list of strings")
        if len(assumption_ids) != len(set(assumption_ids)):
            errors.append("assumption IDs must be unique")

    constraints = case.get("constraints", [])
    if not isinstance(constraints, list) or any(not isinstance(x, str) for x in constraints):
        errors.append("'constraints' must be a list of strings")
    limitations = case.get("limitations", [])
    if not isinstance(limitations, list) or any(not isinstance(x, str) for x in limitations):
        errors.append("'limitations' must be a list of strings")
    return errors


def _normalized_weights(criteria: list[dict[str, Any]], overrides: dict[str, float] | None = None) -> dict[str, float]:
    raw = {c["id"]: float((overrides or {}).get(c["id"], c["weight"])) for c in criteria}
    total = sum(raw.values())
    if total <= 0:
        return {}
    return {key: value / total for key, value in raw.items()}


def _calculate_scores(case: dict[str, Any], weights: dict[str, float]) -> list[dict[str, Any]]:
    criteria = {c["id"]: c for c in case["criteria"]}
    results = []
    for alternative in case["alternatives"]:
        contributions = {}
        total = 0.0
        for cid, weight in weights.items():
            raw = float(alternative["scores"][cid])
            adjusted = raw if criteria[cid].get("direction", "maximize") == "maximize" else SCALE_MAX - raw
            contribution = adjusted * weight
            contributions[cid] = {
                "raw_score": raw,
                "adjusted_score": adjusted,
                "weight": weight,
                "weighted_contribution": contribution,
            }
            total += contribution
        results.append({
            "alternative_id": alternative["id"],
            "alternative_name": alternative["name"],
            "total_score": round(total, 6),
            "contributions": contributions,
            "risks": alternative.get("risks", []),
            "notes": alternative.get("notes", ""),
        })
    return sorted(results, key=lambda row: (-row["total_score"], row["alternative_id"]))


def _winner_ids(ranking: list[dict[str, Any]], tie_tolerance: float) -> list[str]:
    if not ranking:
        return []
    top = ranking[0]["total_score"]
    return [r["alternative_id"] for r in ranking if top - r["total_score"] <= tie_tolerance]


def _sensitivity(case: dict[str, Any], baseline_winner: list[str], tie_tolerance: float) -> dict[str, Any]:
    criteria = case["criteria"]
    base = {c["id"]: float(c["weight"]) for c in criteria}
    scenarios: list[dict[str, Any]] = []

    def add_scenario(name: str, weights: dict[str, float]) -> None:
        normalized = _normalized_weights(criteria, weights)
        if not normalized:
            return
        winners = _winner_ids(_calculate_scores(case, normalized), tie_tolerance)
        scenarios.append({"scenario": name, "winner_ids": winners, "winner_changed": winners != baseline_winner})

    for criterion in criteria:
        cid = criterion["id"]
        for factor in (0.8, 1.2):
            altered = dict(base)
            altered[cid] = base[cid] * factor
            add_scenario(f"{cid}: weight x {factor:.1f}", altered)
        if len(criteria) > 1:
            altered = dict(base)
            altered[cid] = 0.0
            if sum(altered.values()) > 0:
                add_scenario(f"{cid}: excluded", altered)

    changed = [s for s in scenarios if s["winner_changed"]]
    return {
        "method": "one-at-a-time weight perturbation (+/-20%) and leave-one-criterion-out",
        "scenario_count": len(scenarios),
        "winner_changed_scenarios": len(changed),
        "stability": "sensitive" if changed else "stable_under_tested_scenarios",
        "scenarios": scenarios,
        "interpretation": "Sensitivity is conditional on the supplied scores and tested weight changes; it is not a probability or guarantee.",
    }


def analyze_case(case: dict[str, Any], tie_tolerance: float = 0.05) -> dict[str, Any]:
    errors = validate_case(case)
    if errors:
        raise ValueError("Invalid decision case:\n- " + "\n- ".join(errors))
    if not _is_number(tie_tolerance) or tie_tolerance < 0:
        raise ValueError("tie_tolerance must be a finite non-negative number")
    weights = _normalized_weights(case["criteria"])
    ranking = _calculate_scores(case, weights)
    winners = _winner_ids(ranking, float(tie_tolerance))
    winner_names = [r["alternative_name"] for r in ranking if r["alternative_id"] in winners]
    sensitivity = _sensitivity(case, winners, float(tie_tolerance))
    high_impact_unverified = [
        a["id"] for a in case.get("assumptions", [])
        if a.get("impact", "medium") == "high" and a.get("status", "unverified") in {"unverified", "disputed"}
    ]
    return {
        "case_id": case["case_id"],
        "title": case["title"],
        "decision_question": case["decision_question"],
        "objective": case["objective"],
        "method": "weighted additive multi-criteria scoring on a 0–5 scale",
        "score_interpretation": "Scores are structured preference indicators under the entered ratings and weights; they are not probabilities, objective truth values, or forecasts.",
        "normalized_weights": weights,
        "ranking": ranking,
        "winner_ids": winners,
        "winner_names": winner_names,
        "tie": len(winners) > 1,
        "tie_tolerance": float(tie_tolerance),
        "sensitivity": sensitivity,
        "high_impact_unverified_assumptions": high_impact_unverified,
        "constraints": case.get("constraints", []),
        "assumptions": case.get("assumptions", []),
        "limitations": case.get("limitations", []),
        "human_review_required": True,
    }


def render_markdown(result: dict[str, Any]) -> str:
    lines = [
        f"# Decision Analysis: {result['title']}", "",
        f"**Case:** {result['case_id']}", "",
        f"**Question:** {result['decision_question']}", "",
        f"**Objective:** {result['objective']}", "",
        f"**Method:** {result['method']}", "",
        f"> {result['score_interpretation']}", "",
        "## Ranking", "",
        "| Rank | Alternative | Score / 5 |", "|---:|---|---:|",
    ]
    for index, row in enumerate(result["ranking"], start=1):
        lines.append(f"| {index} | {row['alternative_name']} | {row['total_score']:.3f} |")
    lines += ["", "## Score matrix (raw inputs)", "", "All raw ratings use the 0–5 scale. For a minimize criterion, lower raw values are preferable; the engine reverses that value only for weighted calculation.", ""]
    criterion_ids = list(result["normalized_weights"].keys())
    lines.append("| Alternative | " + " | ".join(criterion_ids) + " |")
    lines.append("|---|" + "|".join(["---:"] * len(criterion_ids)) + "|")
    for row in result["ranking"]:
        raw_values = [f"{row['contributions'][cid]['raw_score']:.2f}" for cid in criterion_ids]
        lines.append("| " + row["alternative_name"] + " | " + " | ".join(raw_values) + " |")
    lines += ["", "## Result", ""]
    if result["tie"]:
        lines.append("**The model reports a near-tie within the configured tolerance:** " + ", ".join(result["winner_names"]) + ".")
    else:
        lines.append("**Highest-scoring alternative:** " + ", ".join(result["winner_names"]) + ".")
    lines += ["", "A highest score is not an automatic instruction to act. Validate the inputs, constraints, and real-world consequences before deciding.", "", "## Normalized criteria weights", "", "| Criterion ID | Weight |", "|---|---:|"]
    for cid, weight in result["normalized_weights"].items():
        lines.append(f"| {cid} | {weight:.3f} |")
    lines += ["", "## Option risks and notes", ""]
    for row in result["ranking"]:
        lines.append(f"### {row['alternative_name']}")
        lines.append("- Risks: " + ("; ".join(row["risks"]) if row["risks"] else "None recorded"))
        if row.get("notes"):
            lines.append("- Notes: " + row["notes"])
        lines.append("")
    lines += ["## Sensitivity analysis", "", f"- Stability: **{result['sensitivity']['stability']}**", f"- Changed-winner scenarios: {result['sensitivity']['winner_changed_scenarios']} / {result['sensitivity']['scenario_count']}", "", result["sensitivity"]["interpretation"], ""]
    if result["high_impact_unverified_assumptions"]:
        lines += ["## High-impact assumptions requiring verification", "", *[f"- {aid}" for aid in result["high_impact_unverified_assumptions"]], ""]
    lines += ["## Assumptions", ""]
    if not result["assumptions"]:
        lines.append("_No assumptions recorded._")
    for assumption in result["assumptions"]:
        lines.append(f"- **{assumption['id']}** — {assumption['statement']} (status: {assumption.get('status', 'unverified')}; impact: {assumption.get('impact', 'medium')})")
    lines += ["", "## Constraints", ""]
    lines.extend([f"- {item}" for item in result["constraints"]] or ["_No constraints recorded._"])
    lines += ["", "## Limitations", ""]
    lines.extend([f"- {item}" for item in result["limitations"]] or ["- Ratings and criterion weights are supplied by the analyst and may contain judgment errors.", "- A weighted-sum model is compensatory: a strong score on one criterion can offset a weak score on another.", "- The analysis does not independently verify evidence or predict outcomes."])
    lines += ["", "## Human review", "", "Review high-impact assumptions, non-negotiable constraints, safety implications, and the scorecard before using this result. Record the final human decision separately from the model ranking.", ""]
    return "\n".join(lines)


def load_json(path: str | Path) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("input file must contain one JSON object")
    return data


def write_json(path: str | Path, data: dict[str, Any]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(target)
