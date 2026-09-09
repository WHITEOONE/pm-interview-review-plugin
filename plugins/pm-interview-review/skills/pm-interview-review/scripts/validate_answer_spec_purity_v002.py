"""Validate V27 answer specs that consume only an approved neutral context card."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any


FORBIDDEN = re.compile(r"候选人|学生|原回答|旧回答|答错|失分|整改|诊断|老师|导师|mentor|我|我们|当时", re.I)
CONTEXT_KEYS = ("context_mode", "topic_summary", "interviewer_transition", "why_now", "direct_answer_focus")


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def walk(value: Any, path: str, issues: list[dict[str, str]]) -> None:
    if isinstance(value, str):
        if FORBIDDEN.search(value):
            issues.append({"path": path, "rule": "forbidden_candidate_or_diagnostic_language", "text": value})
    elif isinstance(value, list):
        for index, child in enumerate(value):
            walk(child, f"{path}[{index}]", issues)
    elif isinstance(value, dict):
        for key, child in value.items():
            walk(child, f"{path}.{key}", issues)


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate V27 answer-spec purity.")
    parser.add_argument("--interviewer-only", required=True, type=Path)
    parser.add_argument("--dialogue-context-cards", required=True, type=Path)
    parser.add_argument("--dialogue-context-validation", required=True, type=Path)
    parser.add_argument("--answer-specs", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    interviewer = read_json(args.interviewer_only)
    cards_doc = read_json(args.dialogue_context_cards)
    validation = read_json(args.dialogue_context_validation)
    specs_doc = read_json(args.answer_specs)
    issues: list[dict[str, str]] = []

    if validation.get("status") != "pass" or validation.get("context_cards_sha256") != sha256(args.dialogue_context_cards):
        issues.append({"path": "$.dialogue_context_validation", "rule": "context_card_gate_not_passed", "text": ""})
    if specs_doc.get("input_mode") != "interviewer_only_plus_neutral_context":
        issues.append({"path": "$.input_mode", "rule": "invalid_input_mode", "text": str(specs_doc.get("input_mode", ""))})

    question_ids = {item.get("question_id") for item in interviewer.get("questions", [])}
    cards = {item.get("question_id"): item for item in cards_doc.get("cards", [])}
    for index, spec in enumerate(specs_doc.get("answer_specs", [])):
        prefix = f"$.answer_specs[{index}]"
        for question_id in spec.get("question_ids", []):
            if question_id not in question_ids:
                issues.append({"path": f"{prefix}.question_ids", "rule": "unknown_question_id", "text": str(question_id)})
        context = spec.get("dialogue_context")
        if not isinstance(context, dict):
            issues.append({"path": f"{prefix}.dialogue_context", "rule": "missing_dialogue_context", "text": ""})
        else:
            for key in CONTEXT_KEYS:
                if key not in context:
                    issues.append({"path": f"{prefix}.dialogue_context.{key}", "rule": "missing_context_field", "text": key})
            for question_id in spec.get("question_ids", []):
                card = cards.get(question_id)
                if card is not None:
                    expected = {key: card.get(key) for key in CONTEXT_KEYS}
                    actual = {key: context.get(key) for key in CONTEXT_KEYS}
                    if actual != expected:
                        issues.append({"path": f"{prefix}.dialogue_context", "rule": "context_not_equal_to_approved_card", "text": question_id})
            walk(context, f"{prefix}.dialogue_context", issues)
        for field in ("answer_target", "completion_test", "first_response_shape", "decision_quality_contract", "open_reasoning_graph", "answer_atoms"):
            if field in spec:
                walk(spec[field], f"{prefix}.{field}", issues)

    result = {
        "schema_version": "1.0",
        "mode": "answer_spec_purity_v002",
        "interviewer_only_sha256": sha256(args.interviewer_only),
        "dialogue_context_cards_sha256": sha256(args.dialogue_context_cards),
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
