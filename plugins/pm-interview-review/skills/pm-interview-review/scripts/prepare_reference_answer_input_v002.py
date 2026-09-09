"""Create the V26 candidate-free input for reference-answer generation.

The answer generator receives this allow-list projection only.  New V26 fields
carry the open-question reasoning graph, while every candidate-facing field stays
outside the projection.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


SAFE_SPEC_KEYS = {
    "answer_spec_id", "question_ids", "interviewer_question",
    "necessary_interviewer_context", "question_scope", "secondary_scope",
    "answer_target", "response_artifact", "required_abstraction",
    "answer_space", "evaluation_basis", "decision_quality_contract",
    "open_reasoning_graph", "reference_answer_mode", "completion_test",
    "implementation_contract", "answer_atoms", "project_reference_policy",
    "allowed_project_terms", "permitted_fact_blocks", "permitted_derived_designs",
    "fact_boundaries", "first_response_shape",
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


def require_matching_pass(path: Path, source_path: Path, label: str) -> dict[str, Any]:
    report = read_json(path)
    if report.get("status") != "pass":
        raise ValueError(f"{label} gate did not pass")
    if report.get("answer_specs_sha256") != sha256(source_path):
        raise ValueError(f"{label} report does not match answer specs")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Build V26 candidate-free reference-answer input.")
    parser.add_argument("--answer-specs", required=True, type=Path)
    parser.add_argument("--analysis-result", required=True, type=Path)
    parser.add_argument("--answer-spec-purity", required=True, type=Path)
    parser.add_argument("--answer-spec-contract", required=True, type=Path)
    parser.add_argument("--open-reasoning-graph", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--input-version", default="v005")
    args = parser.parse_args()

    specs_doc = read_json(args.answer_specs)
    analysis_doc = read_json(args.analysis_result)
    purity = read_json(args.answer_spec_purity)
    if purity.get("status") != "pass" or purity.get("answer_specs_sha256") != sha256(args.answer_specs):
        raise ValueError("answer spec purity gate did not pass or does not match")
    artifact_contract = require_matching_pass(args.answer_spec_contract, args.answer_specs, "answer spec contract")
    if not artifact_contract.get("require_answer_space"):
        raise ValueError("answer spec contract was not produced with answer-space validation")
    graph_contract = require_matching_pass(args.open_reasoning_graph, args.answer_specs, "open reasoning graph")

    specs = {item.get("answer_spec_id"): item for item in specs_doc.get("answer_specs", []) if item.get("answer_spec_id")}
    answers: list[dict[str, Any]] = []
    seen: set[str] = set()
    for finding in analysis_doc.get("findings", []):
        finding_id = finding.get("finding_id")
        spec_id = finding.get("answer_spec_id")
        if not finding_id or not spec_id or spec_id not in specs:
            raise ValueError("Each finding must reference an existing answer spec")
        if finding_id in seen:
            raise ValueError(f"Duplicate finding_id: {finding_id}")
        seen.add(finding_id)
        answers.append(
            {
                "finding_id": finding_id,
                "answer_spec_id": spec_id,
                "answer_spec": {key: specs[spec_id][key] for key in SAFE_SPEC_KEYS if key in specs[spec_id]},
            }
        )

    output = {
        "schema_version": "1.1",
        "reference_answer_input_id": f"{analysis_doc.get('case_id', 'case')}-reference-answer-input-{args.input_version}",
        "case_id": analysis_doc.get("case_id", ""),
        "answer_spec_prompt_version": specs_doc.get("answer_spec_prompt_version", ""),
        "source_answer_specs_sha256": sha256(args.answer_specs),
        "answer_spec_purity_sha256": sha256(args.answer_spec_purity),
        "answer_spec_contract_sha256": sha256(args.answer_spec_contract),
        "open_reasoning_graph_sha256": sha256(args.open_reasoning_graph),
        "projection_notice": "Allow-list projection only. It contains no candidate answer, diagnosis, severity, remediation, transcript evidence, teacher feedback, candidate project narrative, or candidate-specific context.",
        "answers": answers,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(output, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


if __name__ == "__main__":
    main()
