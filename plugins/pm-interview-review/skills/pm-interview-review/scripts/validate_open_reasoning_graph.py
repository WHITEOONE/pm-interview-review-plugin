"""Structural release gate for V26 open-question reasoning graphs.

The gate verifies that a candidate-free answer spec makes the expected reasoning
shape explicit before the candidate answer is read.  It intentionally does not
judge whether a particular domain dimension is good; that remains an LLM task.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


MODES = {"choice_framework", "principle_framework"}


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate V26 open-question reasoning graphs.")
    parser.add_argument("--answer-specs", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    specs_doc = read_json(args.answer_specs)
    checks: list[dict[str, Any]] = []
    for spec in specs_doc.get("answer_specs", []):
        issues: list[str] = []
        if spec.get("answer_space") == "open":
            graph = spec.get("open_reasoning_graph")
            if not isinstance(graph, dict):
                issues.append("missing_open_reasoning_graph")
            else:
                mode = graph.get("mode")
                if mode not in MODES:
                    issues.append("missing_or_invalid_open_reasoning_graph.mode")
                for field in ("core_proposition", "conditional_rules", "feedback_loop", "illustration_boundary"):
                    if not nonempty(graph.get(field)):
                        issues.append(f"missing_open_reasoning_graph.{field}")
                dimensions = graph.get("decision_dimensions")
                if not isinstance(dimensions, list):
                    issues.append("missing_open_reasoning_graph.decision_dimensions")
                    dimensions = []
                minimum = 2 if mode == "principle_framework" else 1
                if len(dimensions) < minimum:
                    issues.append("insufficient_independent_decision_dimensions")
                for index, dimension in enumerate(dimensions):
                    if not isinstance(dimension, dict) or not nonempty(dimension.get("dimension")):
                        issues.append(f"missing_open_reasoning_graph.decision_dimensions[{index}].dimension")
                    elif not nonempty(dimension.get("why_it_changes_judgment")):
                        issues.append(f"missing_open_reasoning_graph.decision_dimensions[{index}].why_it_changes_judgment")
            if spec.get("question_scope") == "generic_capability":
                if spec.get("project_reference_policy") != "forbidden":
                    issues.append("generic_capability_requires_project_reference_policy_forbidden")
                if spec.get("allowed_project_terms"):
                    issues.append("generic_capability_forbids_allowed_project_terms")
        checks.append(
            {
                "answer_spec_id": spec.get("answer_spec_id", ""),
                "answer_space": spec.get("answer_space", ""),
                "question_scope": spec.get("question_scope", ""),
                "status": "pass" if not issues else "rewrite_required",
                "issues": issues,
            }
        )

    result = {
        "schema_version": "1.0",
        "mode": "open_reasoning_graph",
        "answer_specs_sha256": sha256(args.answer_specs),
        "status": "pass" if all(item["status"] == "pass" for item in checks) else "rewrite_required",
        "checks": checks,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    if result["status"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
