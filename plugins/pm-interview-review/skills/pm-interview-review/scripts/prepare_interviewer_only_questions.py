"""Create a candidate-free question projection for V22 answer-spec generation.

The script only follows `question_evidence_ids` from the QA split.  It never reads
`answer_evidence_ids`, so an answer-spec generator can be given this file without
receiving a candidate response by accident.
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


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Project only interviewer questions from a QA split."
    )
    parser.add_argument("--qa-items", required=True, type=Path)
    parser.add_argument("--transcript-evidence", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    qa_doc = read_json(args.qa_items)
    evidence_doc = read_json(args.transcript_evidence)
    evidence_by_id = {
        item["transcript_evidence_id"]: item
        for item in evidence_doc
        if item.get("transcript_evidence_id")
    }

    questions: list[dict[str, Any]] = []
    for item in qa_doc.get("qa_items", []):
        question_ids = item.get("question_evidence_ids", [])
        turns: list[dict[str, str]] = []
        for evidence_id in question_ids:
            evidence = evidence_by_id.get(evidence_id)
            if evidence is None:
                raise ValueError(f"missing question evidence {evidence_id}")
            turns.append(
                {
                    "transcript_evidence_id": evidence_id,
                    "timestamp": str(evidence.get("timestamp", "")),
                    "text": str(evidence.get("text", "")),
                }
            )
        questions.append(
            {
                "question_id": item.get("question_id", ""),
                "scope_hint": item.get("scope", ""),
                "project_id": item.get("project_id", ""),
                "topic": item.get("topic", ""),
                "interviewer_turns": turns,
            }
        )

    result = {
        "schema_version": "1.0",
        "case_id": qa_doc.get("case_id", ""),
        "source_qa_items_sha256": sha256(args.qa_items),
        "source_transcript_evidence_sha256": sha256(args.transcript_evidence),
        "projection_notice": (
            "This file contains only question_evidence_ids from the QA split. "
            "Candidate answer evidence and candidate text are intentionally absent."
        ),
        "questions": questions,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


if __name__ == "__main__":
    main()
