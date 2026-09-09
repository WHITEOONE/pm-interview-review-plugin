"""Validate the response-artifact contract required by answer-spec V3.

This is a structural release gate.  It cannot decide semantics itself; it ensures
the candidate-free answer card explicitly states the delivery object that later
LLM diagnosis and blind validation must evaluate.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


ARTIFACTS = {"proposition", "judgment", "implementation", "retrospective"}
ABSTRACTIONS = {"conceptual", "mechanism", "executable"}
ANSWER_SPACES = {"determinate", "open"}
EVALUATION_BASES = {"factual_correctness", "decision_quality"}
IMPLEMENTATION_FIELDS = {
    "decision_or_flow",
    "intervention_mechanism",
    "observable_outcome",
}
DECISION_QUALITY_FIELDS = {
    "selection_principle",
    "reasoning_link",
    "illustration_boundary",
}


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate answer-spec response artifacts.")
    parser.add_argument("--answer-specs", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--require-answer-space",
        action="store_true",
        help="Require the V25 answer-space and decision-quality contract fields.",
    )
    args = parser.parse_args()

    specs_doc = read_json(args.answer_specs)
    issues: list[dict[str, str]] = []
    checks: list[dict[str, Any]] = []
    for index, spec in enumerate(specs_doc.get("answer_specs", [])):
        prefix = f"$.answer_specs[{index}]"
        item_issues: list[str] = []
        artifact = spec.get("response_artifact")
        abstraction = spec.get("required_abstraction")
        if artifact not in ARTIFACTS:
            item_issues.append("missing_or_invalid_response_artifact")
        if abstraction not in ABSTRACTIONS:
            item_issues.append("missing_or_invalid_required_abstraction")
        if not nonempty_string(spec.get("completion_test")):
            item_issues.append("missing_completion_test")
        if artifact == "implementation":
            if abstraction != "executable":
                item_issues.append("implementation_requires_executable_abstraction")
            contract = spec.get("implementation_contract")
            if not isinstance(contract, dict):
                item_issues.append("missing_implementation_contract")
            else:
                for field in IMPLEMENTATION_FIELDS:
                    if not nonempty_string(contract.get(field)):
                        item_issues.append(f"missing_implementation_contract.{field}")
        if args.require_answer_space:
            answer_space = spec.get("answer_space")
            evaluation_basis = spec.get("evaluation_basis")
            if answer_space not in ANSWER_SPACES:
                item_issues.append("missing_or_invalid_answer_space")
            if evaluation_basis not in EVALUATION_BASES:
                item_issues.append("missing_or_invalid_evaluation_basis")
            elif answer_space == "determinate" and evaluation_basis != "factual_correctness":
                item_issues.append("determinate_requires_factual_correctness")
            elif answer_space == "open" and evaluation_basis != "decision_quality":
                item_issues.append("open_requires_decision_quality")
            if answer_space == "open":
                contract = spec.get("decision_quality_contract")
                if not isinstance(contract, dict):
                    item_issues.append("missing_decision_quality_contract")
                else:
                    for field in DECISION_QUALITY_FIELDS:
                        if not nonempty_string(contract.get(field)):
                            item_issues.append(f"missing_decision_quality_contract.{field}")
                if spec.get("reference_answer_mode") != "reasoning_scaffold":
                    item_issues.append("open_requires_reasoning_scaffold")
            elif spec.get("reference_answer_mode") not in {"direct", "reasoning_scaffold"}:
                item_issues.append("missing_or_invalid_reference_answer_mode")
        if item_issues:
            for issue in item_issues:
                issues.append({"path": prefix, "rule": issue, "text": str(spec.get("answer_spec_id", ""))})
        checks.append(
            {
                "answer_spec_id": spec.get("answer_spec_id", ""),
                "response_artifact": artifact,
                "required_abstraction": abstraction,
                "answer_space": spec.get("answer_space", ""),
                "evaluation_basis": spec.get("evaluation_basis", ""),
                "reference_answer_mode": spec.get("reference_answer_mode", ""),
                "status": "pass" if not item_issues else "rewrite_required",
                "issues": item_issues,
            }
        )

    result = {
        "schema_version": "1.1",
        "mode": "response_artifact_contract",
        "require_answer_space": args.require_answer_space,
        "answer_specs_sha256": sha256(args.answer_specs),
        "status": "pass" if not issues else "rewrite_required",
        "checks": checks,
        "issues": issues,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    if issues:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
