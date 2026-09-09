"""Release gate for V27 neutral dialogue-context cards."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any


MODES = {"none", "topic_continuation", "scope_redefinition"}
TEXT_FIELDS = ("topic_summary", "interviewer_transition", "why_now")
FORBIDDEN = re.compile(r"候选人|学生|原回答|旧回答|答错|失分|整改|诊断|老师|导师|mentor|我|我们|当时", re.I)


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def compact(text: str) -> str:
    return re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", text)


def phrases(text: str, width: int = 6) -> set[str]:
    value = compact(text)
    return {value[index:index + width] for index in range(max(0, len(value) - width + 1))}


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate V27 neutral dialogue-context cards.")
    parser.add_argument("--context-input", required=True, type=Path)
    parser.add_argument("--context-cards", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    source = read_json(args.context_input)
    cards_doc = read_json(args.context_cards)
    source_by_id = {item.get("question_id"): item for item in source.get("questions", [])}
    issues: list[dict[str, str]] = []
    checks: list[dict[str, Any]] = []

    if cards_doc.get("source_context_input_sha256") != sha256(args.context_input):
        issues.append({"path": "$.source_context_input_sha256", "rule": "source_hash_mismatch", "text": ""})

    for index, card in enumerate(cards_doc.get("cards", [])):
        prefix = f"$.cards[{index}]"
        item_issues: list[str] = []
        question_id = card.get("question_id", "")
        source_item = source_by_id.get(question_id)
        if source_item is None:
            item_issues.append("unknown_question_id")
            source_item = {"preceding_window": []}
        if card.get("context_mode") not in MODES:
            item_issues.append("missing_or_invalid_context_mode")
        if card.get("candidate_detail_policy") != "abstraction_only":
            item_issues.append("missing_abstraction_only_policy")
        for field in TEXT_FIELDS:
            value = card.get(field)
            if not isinstance(value, str) or not value.strip():
                item_issues.append(f"missing_{field}")
            elif FORBIDDEN.search(value):
                item_issues.append(f"forbidden_candidate_or_diagnostic_language.{field}")
        focus = card.get("direct_answer_focus")
        if not isinstance(focus, list) or not focus or not all(isinstance(item, str) and item.strip() for item in focus):
            item_issues.append("missing_direct_answer_focus")
        elif any(FORBIDDEN.search(item) for item in focus):
            item_issues.append("forbidden_candidate_or_diagnostic_language.direct_answer_focus")

        source_window_ids = [turn.get("transcript_evidence_id", "") for turn in source_item.get("preceding_window", [])]
        if card.get("source_window_evidence_ids") != source_window_ids:
            item_issues.append("source_window_mismatch")

        candidate_text = "".join(
            str(turn.get("text", ""))
            for turn in source_item.get("preceding_window", [])
            if turn.get("role") == "candidate_or_other"
        )
        interviewer_text = "".join(
            str(turn.get("text", ""))
            for turn in source_item.get("preceding_window", [])
            if turn.get("role") == "interviewer"
        )
        card_text = "".join(str(card.get(field, "")) for field in TEXT_FIELDS) + "".join(card.get("direct_answer_focus", []))
        copied = (phrases(candidate_text) - phrases(interviewer_text)) & phrases(card_text)
        if copied:
            item_issues.append("candidate_exclusive_phrase_copied")
        checks.append({"question_id": question_id, "status": "rewrite_required" if item_issues else "pass", "issues": item_issues})
        for rule in item_issues:
            issues.append({"path": prefix, "rule": rule, "text": question_id})

    result = {
        "schema_version": "1.0",
        "mode": "dialogue_context_card",
        "context_input_sha256": sha256(args.context_input),
        "context_cards_sha256": sha256(args.context_cards),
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
