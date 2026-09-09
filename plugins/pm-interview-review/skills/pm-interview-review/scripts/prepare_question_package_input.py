"""Prepare bounded transcript windows for question-package reconstruction.

The script does not infer intent.  It preserves the QA split as a locator and
includes nearby raw turns so the package prompt can distinguish a question,
clarification and the start of a substantive answer.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def compact_turn(turn: dict[str, Any]) -> dict[str, str]:
    return {
        "transcript_evidence_id": str(turn.get("transcript_evidence_id", "")),
        "speaker": str(turn.get("speaker", "")),
        "timestamp": str(turn.get("timestamp", "")),
        "text": str(turn.get("text", "")),
    }


def item_evidence_ids(item: dict[str, Any]) -> list[str]:
    explicit = item.get("question_evidence_ids")
    if isinstance(explicit, list) and explicit:
        return [str(value) for value in explicit]
    related = item.get("transcript_evidence_ids", [])
    if isinstance(related, list):
        return [str(value) for value in related]
    return []


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Prepare raw transcript windows for interviewer question-package reconstruction."
    )
    parser.add_argument("--qa-items", required=True, type=Path)
    parser.add_argument("--transcript-evidence", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--context-turns",
        type=int,
        default=4,
        help="How many turns before and after the QA item's evidence to include.",
    )
    args = parser.parse_args()

    qa_doc = read_json(args.qa_items)
    evidence_doc = read_json(args.transcript_evidence)
    if not isinstance(evidence_doc, list):
        raise ValueError("transcript evidence must be a JSON array")

    evidence_index = {
        str(turn.get("transcript_evidence_id")): position
        for position, turn in enumerate(evidence_doc)
        if turn.get("transcript_evidence_id")
    }
    questions: list[dict[str, Any]] = []
    for item in qa_doc.get("qa_items", []):
        if not isinstance(item, dict):
            continue
        related_ids = item_evidence_ids(item)
        positions = [evidence_index[evidence_id] for evidence_id in related_ids if evidence_id in evidence_index]
        if not positions:
            questions.append(
                {
                    "question_id": str(item.get("question_id", "")),
                    "split_question_summary": str(item.get("question", "")),
                    "parent_question_id": item.get("parent_question_id"),
                    "project_id": item.get("provisional_project_id", ""),
                    "related_evidence_ids": related_ids,
                    "timeline_window": [],
                    "input_warning": "No related transcript evidence could be resolved.",
                }
            )
            continue
        start = max(0, min(positions) - args.context_turns)
        end = min(len(evidence_doc), max(positions) + args.context_turns + 1)
        questions.append(
            {
                "question_id": str(item.get("question_id", "")),
                "split_question_summary": str(item.get("question", "")),
                "parent_question_id": item.get("parent_question_id"),
                "question_type": item.get("question_type", "unknown"),
                "project_id": item.get("provisional_project_id", ""),
                "related_evidence_ids": related_ids,
                "timeline_window": [compact_turn(turn) for turn in evidence_doc[start:end]],
                "input_warning": "",
            }
        )

    output = {
        "schema_version": "1.0",
        "case_id": qa_doc.get("case_id", ""),
        "source_qa_items_sha256": sha256(args.qa_items),
        "source_transcript_evidence_sha256": sha256(args.transcript_evidence),
        "instructions": (
            "Use the raw timeline to identify the question-formation cutoff. "
            "Do not use candidate turns after that cutoff to infer the original question intent."
        ),
        "questions": questions,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(output, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


if __name__ == "__main__":
    main()
