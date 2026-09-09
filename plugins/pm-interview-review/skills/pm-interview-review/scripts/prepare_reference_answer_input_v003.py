"""Build V27 reference-answer input with a validated neutral dialogue context."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


SAFE_SPEC_KEYS = {
    "answer_spec_id", "question_ids", "interviewer_question", "necessary_interviewer_context",
    "dialogue_context", "question_scope", "secondary_scope", "answer_target", "response_artifact",
    "required_abstraction", "answer_space", "evaluation_basis", "decision_quality_contract",
    "open_reasoning_graph", "reference_answer_mode", "completion_test", "implementation_contract",
    "answer_atoms", "project_reference_policy", "allowed_project_terms", "permitted_fact_blocks",
    "permitted_derived_designs", "fact_boundaries", "first_response_shape",
}
CONTEXT_SAFE_KEYS = {"context_mode", "topic_summary", "interviewer_transition", "why_now", "direct_answer_focus"}


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require_pass(path: Path, source_path: Path, field: str, label: str) -> None:
    report = read_json(path)
    if report.get("status") != "pass" or report.get(field) != sha256(source_path):
        raise ValueError(f"{label} gate did not pass or does not match source")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build V27 candidate-free reference-answer input.")
    parser.add_argument("--answer-specs", required=True, type=Path)
    parser.add_argument("--analysis-result", required=True, type=Path)
    parser.add_argument("--answer-spec-purity", required=True, type=Path)
    parser.add_argument("--answer-spec-contract", required=True, type=Path)
    parser.add_argument("--open-reasoning-graph", required=True, type=Path)
    parser.add_argument("--dialogue-context-validation", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--input-version", default="v006")
    args = parser.parse_args()

    specs_doc = read_json(args.answer_specs)
    analysis_doc = read_json(args.analysis_result)
    require_pass(args.answer_spec_purity, args.answer_specs, "answer_specs_sha256", "answer-spec purity")
    require_pass(args.answer_spec_contract, args.answer_specs, "answer_specs_sha256", "answer-spec contract")
    require_pass(args.open_reasoning_graph, args.answer_specs, "answer_specs_sha256", "open-reasoning graph")
    context_validation = read_json(args.dialogue_context_validation)
    if context_validation.get("status") != "pass":
        raise ValueError("dialogue-context validation did not pass")

    specs = {item.get("answer_spec_id"): item for item in specs_doc.get("answer_specs", [])}
    answers: list[dict[str, Any]] = []
    for finding in analysis_doc.get("findings", []):
        finding_id = finding.get("finding_id")
        spec_id = finding.get("answer_spec_id")
        if not finding_id or spec_id not in specs:
            raise ValueError("Each finding must reference an existing answer spec")
        spec = specs[spec_id]
        projection = {key: spec[key] for key in SAFE_SPEC_KEYS if key in spec}
        if isinstance(projection.get("dialogue_context"), dict):
            projection["dialogue_context"] = {
                key: projection["dialogue_context"].get(key) for key in CONTEXT_SAFE_KEYS
            }
        answers.append({"finding_id": finding_id, "answer_spec_id": spec_id, "answer_spec": projection})

    result = {
        "schema_version": "1.2",
        "reference_answer_input_id": f"{analysis_doc.get('case_id', 'case')}-reference-answer-input-{args.input_version}",
        "case_id": analysis_doc.get("case_id", ""),
        "answer_spec_prompt_version": specs_doc.get("answer_spec_prompt_version", ""),
        "source_answer_specs_sha256": sha256(args.answer_specs),
        "answer_spec_purity_sha256": sha256(args.answer_spec_purity),
        "answer_spec_contract_sha256": sha256(args.answer_spec_contract),
        "open_reasoning_graph_sha256": sha256(args.open_reasoning_graph),
        "dialogue_context_validation_sha256": sha256(args.dialogue_context_validation),
        "projection_notice": "Allow-list projection only. It contains no candidate answer, diagnosis, severity, remediation, transcript evidence, teacher feedback, candidate project narrative, or candidate-specific context. Dialogue context is neutral topic and transition information only.",
        "answers": answers,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


if __name__ == "__main__":
    main()
