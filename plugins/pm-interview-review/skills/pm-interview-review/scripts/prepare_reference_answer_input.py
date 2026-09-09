"""Build a provenance-preserving, candidate-free input for reference answers.

The script intentionally projects only approved answer-spec fields.  It may read an
analysis result to learn which answer specs need an answer, but never copies the
diagnosis, transcript evidence, remediation, or candidate content into the output.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


SAFE_SPEC_KEYS = {
    "answer_spec_id",
    "question_ids",
    "interviewer_question",
    "necessary_interviewer_context",
    "question_scope",
    "secondary_scope",
    "answer_target",
    "response_artifact",
    "required_abstraction",
    "answer_space",
    "evaluation_basis",
    "decision_quality_contract",
    "reference_answer_mode",
    "completion_test",
    "implementation_contract",
    "answer_atoms",
    "project_reference_policy",
    "allowed_project_terms",
    "permitted_fact_blocks",
    "permitted_derived_designs",
    "fact_boundaries",
    "first_response_shape",
}


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_spec(spec: dict[str, Any]) -> dict[str, Any]:
    return {key: spec[key] for key in SAFE_SPEC_KEYS if key in spec}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create a candidate-free reference-answer input from answer specs."
    )
    parser.add_argument("--answer-specs", required=True, type=Path)
    parser.add_argument("--analysis-result", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--answer-spec-purity", type=Path)
    parser.add_argument("--require-answer-spec-purity", action="store_true")
    parser.add_argument("--answer-spec-contract", type=Path)
    parser.add_argument("--require-answer-spec-contract", action="store_true")
    parser.add_argument(
        "--require-answer-space-contract",
        action="store_true",
        help="Require a V25 answer-space contract report produced with --require-answer-space.",
    )
    parser.add_argument("--input-version", default="v001")
    args = parser.parse_args()

    specs_doc = read_json(args.answer_specs)
    analysis_doc = read_json(args.analysis_result)
    purity_doc: dict[str, Any] | None = None
    if args.require_answer_spec_purity and not args.answer_spec_purity:
        raise ValueError("--require-answer-spec-purity requires --answer-spec-purity")
    if args.answer_spec_purity:
        purity_doc = read_json(args.answer_spec_purity)
        if purity_doc.get("status") != "pass":
            raise ValueError("answer spec purity gate did not pass")
        if purity_doc.get("answer_specs_sha256") != sha256(args.answer_specs):
            raise ValueError("answer spec purity report does not match answer specs")
    if args.require_answer_spec_contract and not args.answer_spec_contract:
        raise ValueError("--require-answer-spec-contract requires --answer-spec-contract")
    contract_doc: dict[str, Any] | None = None
    if args.answer_spec_contract:
        contract_doc = read_json(args.answer_spec_contract)
        if contract_doc.get("status") != "pass":
            raise ValueError("response artifact contract gate did not pass")
        if contract_doc.get("answer_specs_sha256") != sha256(args.answer_specs):
            raise ValueError("response artifact contract report does not match answer specs")
        if args.require_answer_space_contract and not contract_doc.get("require_answer_space"):
            raise ValueError("answer space contract report was not produced with --require-answer-space")
    elif args.require_answer_space_contract:
        raise ValueError("--require-answer-space-contract requires --answer-spec-contract")
    specs = {
        spec["answer_spec_id"]: spec
        for spec in specs_doc.get("answer_specs", [])
        if spec.get("answer_spec_id")
    }

    answers: list[dict[str, Any]] = []
    seen_finding_ids: set[str] = set()
    for finding in analysis_doc.get("findings", []):
        finding_id = finding.get("finding_id")
        spec_id = finding.get("answer_spec_id")
        if not finding_id or not spec_id:
            raise ValueError(
                "Each V21 finding must contain finding_id and answer_spec_id; "
                f"got {finding_id!r}/{spec_id!r}."
            )
        if finding_id in seen_finding_ids:
            raise ValueError(f"Duplicate finding_id: {finding_id}")
        if spec_id not in specs:
            raise ValueError(f"Finding {finding_id} points to missing answer spec {spec_id}.")
        seen_finding_ids.add(finding_id)
        answers.append(
            {
                "finding_id": finding_id,
                "answer_spec_id": spec_id,
                "answer_spec": safe_spec(specs[spec_id]),
            }
        )

    output = {
        "schema_version": "1.0",
        "reference_answer_input_id": (
            f"{analysis_doc.get('case_id', 'case')}-reference-answer-input-{args.input_version}"
        ),
        "case_id": analysis_doc.get("case_id", ""),
        "answer_spec_prompt_version": specs_doc.get("answer_spec_prompt_version", ""),
        "source_answer_specs_sha256": sha256(args.answer_specs),
        "answer_spec_purity_sha256": sha256(args.answer_spec_purity) if purity_doc else "",
        "answer_spec_contract_sha256": sha256(args.answer_spec_contract) if contract_doc else "",
        "projection_notice": (
            "This artifact is generated by an allow-list projection. It contains no "
            "candidate answers, diagnoses, severity labels, remediation, transcript "
            "evidence, or teacher feedback."
        ),
        "answers": answers,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as file:
        json.dump(output, file, ensure_ascii=False, indent=2)
        file.write("\n")


if __name__ == "__main__":
    main()
