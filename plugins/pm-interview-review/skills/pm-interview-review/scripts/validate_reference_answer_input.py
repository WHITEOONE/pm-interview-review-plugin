"""Static release checks for the V21 reference-answer data boundary.

This is deliberately a narrow structural guard. Semantic checks still belong to the
blind Validator prompt, while this script prevents accidental reuse of an old V20
artifact or accidental injection of diagnosis/candidate fields into the answer input.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


FORBIDDEN_SERIALIZED_KEYS = {
    "diagnosis",
    "remediation",
    "severity",
    "candidate_answer",
    "candidate_answers",
    "student_narrative",
    "transcript_evidence_ids",
    "bad_answer",
    "why_bad",
    "teacher_feedback",
}

OPEN_ANSWER_SPACE = "open"
DECISION_QUALITY = "decision_quality"
REASONING_SCAFFOLD = "reasoning_scaffold"
DECISION_QUALITY_FIELDS = {
    "selection_principle",
    "reasoning_link",
    "illustration_boundary",
}


def nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def recursively_find_forbidden(value: Any, path: str = "$") -> list[str]:
    issues: list[str] = []
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}.{key}"
            if key in FORBIDDEN_SERIALIZED_KEYS:
                issues.append(child_path)
            issues.extend(recursively_find_forbidden(child, child_path))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            issues.extend(recursively_find_forbidden(child, f"{path}[{index}]"))
    return issues


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate V21 reference-answer isolation.")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--answers", type=Path)
    parser.add_argument(
        "--require-answer-space",
        action="store_true",
        help="Require the V25 open-question fields in every projected answer spec.",
    )
    args = parser.parse_args()

    input_doc = read_json(args.input)
    issues = recursively_find_forbidden(input_doc)
    for item in input_doc.get("answers", []):
        spec = item.get("answer_spec", {})
        policy = spec.get("project_reference_policy")
        if policy == "forbidden" and (
            spec.get("allowed_project_terms") or spec.get("permitted_fact_blocks")
        ):
            issues.append(
                f"answer_spec[{item.get('answer_spec_id')}]: forbidden policy has project facts"
            )
        if args.require_answer_space:
            answer_space = spec.get("answer_space")
            if answer_space not in {"determinate", OPEN_ANSWER_SPACE}:
                issues.append(f"answer_spec[{item.get('answer_spec_id')}]: invalid answer_space")
                continue
            if answer_space == OPEN_ANSWER_SPACE:
                if spec.get("evaluation_basis") != DECISION_QUALITY:
                    issues.append(
                        f"answer_spec[{item.get('answer_spec_id')}]: open question lacks decision_quality basis"
                    )
                if spec.get("reference_answer_mode") != REASONING_SCAFFOLD:
                    issues.append(
                        f"answer_spec[{item.get('answer_spec_id')}]: open question lacks reasoning_scaffold mode"
                    )
                contract = spec.get("decision_quality_contract")
                if not isinstance(contract, dict) or any(
                    not isinstance(contract.get(field), str) or not contract[field].strip()
                    for field in DECISION_QUALITY_FIELDS
                ):
                    issues.append(
                        f"answer_spec[{item.get('answer_spec_id')}]: incomplete decision_quality_contract"
                    )

    result: dict[str, Any] = {
        "input": str(args.input),
        "input_sha256": sha256(args.input),
        "require_answer_space": args.require_answer_space,
        "status": "pass" if not issues else "fail",
        "issues": issues,
    }

    if args.answers:
        answer_doc = read_json(args.answers)
        result["answers"] = str(args.answers)
        result["answers_input_id_matches"] = (
            answer_doc.get("reference_answer_input_id")
            == input_doc.get("reference_answer_input_id")
        )
        result["answers_input_sha256_matches"] = (
            answer_doc.get("reference_answer_input_sha256") == result["input_sha256"]
        )
        if not result["answers_input_id_matches"]:
            issues.append("reference_answer_input_id mismatch")
        if not result["answers_input_sha256_matches"]:
            issues.append("reference_answer_input_sha256 mismatch")
        result["status"] = "pass" if not issues else "fail"

    print(json.dumps(result, ensure_ascii=False, indent=2))
    if issues:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
