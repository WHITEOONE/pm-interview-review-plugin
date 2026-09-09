"""Release gate for V22 answer specs.

This guard does not try to judge product quality.  It rejects answer cards that
carry diagnostic, candidate-facing, or contrastive repair language into the
candidate-free reference-answer input.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any


REPAIR_PATTERNS = {
    "candidate_or_student": re.compile(r"候选人|学生|原回答|旧回答|答错|失分|整改|诊断|老师|mentor", re.I),
    "contrastive_repair": re.compile(r"而非|不要|不应|不能|不可|不得|只按|仅按|不是简单|不要像", re.I),
}

EXPOSED_TEXT_PATHS = {
    "necessary_interviewer_context",
    "answer_target",
    "completion_test",
    "first_response_shape",
}


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def scan(text: str, path: str, issues: list[dict[str, str]]) -> None:
    for name, pattern in REPAIR_PATTERNS.items():
        if pattern.search(text):
            issues.append({"path": path, "rule": name, "text": text})


def scan_nested(value: Any, path: str, issues: list[dict[str, str]]) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            scan_nested(child, f"{path}.{key}", issues)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            scan_nested(child, f"{path}[{index}]", issues)
    elif isinstance(value, str):
        scan(value, path, issues)


def compact(text: str) -> str:
    return re.sub(r"\s+|[，。；：、！？!?‘’“”\"'（）()\[\]{}]", "", text)


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate V22 answer-spec purity.")
    parser.add_argument("--interviewer-only", required=True, type=Path)
    parser.add_argument("--answer-specs", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    interviewer_only = read_json(args.interviewer_only)
    specs_doc = read_json(args.answer_specs)
    issues: list[dict[str, str]] = []

    if specs_doc.get("input_mode") != "interviewer_only":
        issues.append({"path": "$.input_mode", "rule": "input_mode", "text": "must be interviewer_only"})

    interviewer_questions = {
        item.get("question_id"): "".join(
            str(turn.get("text", "")) for turn in item.get("interviewer_turns", [])
        )
        for item in interviewer_only.get("questions", [])
    }
    question_ids = set(interviewer_questions)
    for index, spec in enumerate(specs_doc.get("answer_specs", [])):
        prefix = f"$.answer_specs[{index}]"
        for question_id in spec.get("question_ids", []):
            if question_id not in question_ids:
                issues.append(
                    {"path": f"{prefix}.question_ids", "rule": "unknown_question_id", "text": str(question_id)}
                )
        for key in EXPOSED_TEXT_PATHS:
            value = spec.get(key, "")
            if isinstance(value, str):
                scan(value, f"{prefix}.{key}", issues)
        context = str(spec.get("necessary_interviewer_context", ""))
        if context:
            source_text = "".join(interviewer_questions.get(question_id, "") for question_id in spec.get("question_ids", []))
            if compact(context) not in compact(source_text):
                issues.append(
                    {
                        "path": f"{prefix}.necessary_interviewer_context",
                        "rule": "context_not_verbatim_from_interviewer_projection",
                        "text": context,
                    }
                )
        for atom_index, atom in enumerate(spec.get("answer_atoms", [])):
            scan(str(atom.get("asked", "")), f"{prefix}.answer_atoms[{atom_index}].asked", issues)
            scan(
                str(atom.get("required_response", "")),
                f"{prefix}.answer_atoms[{atom_index}].required_response",
                issues,
            )
        for design_index, design in enumerate(spec.get("permitted_derived_designs", [])):
            scan(
                str(design.get("design", "")),
                f"{prefix}.permitted_derived_designs[{design_index}].design",
                issues,
            )
        implementation_contract = spec.get("implementation_contract", {})
        if isinstance(implementation_contract, dict):
            for field, value in implementation_contract.items():
                scan(str(value), f"{prefix}.implementation_contract.{field}", issues)
        decision_quality_contract = spec.get("decision_quality_contract", {})
        if isinstance(decision_quality_contract, dict):
            for field, value in decision_quality_contract.items():
                scan(str(value), f"{prefix}.decision_quality_contract.{field}", issues)

    result = {
        "schema_version": "1.0",
        "mode": "answer_spec_purity",
        "interviewer_only_sha256": sha256(args.interviewer_only),
        "answer_specs_sha256": sha256(args.answer_specs),
        "status": "pass" if not issues else "rewrite_required",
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
