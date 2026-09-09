"""Create a bounded dialogue window for V27 intent-context extraction.

This input may contain previous candidate turns solely so the context extractor can
recover why the interviewer asks the current question now.  It must never be used
as input to diagnosis cards or reference-answer generation.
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
    parser = argparse.ArgumentParser(description="Build a bounded dialogue-context input for V27.")
    parser.add_argument("--qa-items", required=True, type=Path)
    parser.add_argument("--transcript-evidence", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--preceding-turns", type=int, default=4)
    args = parser.parse_args()

    qa_doc = read_json(args.qa_items)
    evidence = read_json(args.transcript_evidence)
    by_id = {item.get("transcript_evidence_id"): item for item in evidence}
    positions = {item.get("transcript_evidence_id"): index for index, item in enumerate(evidence)}
    questions: list[dict[str, Any]] = []

    for item in qa_doc.get("qa_items", []):
        question_ids = list(item.get("question_evidence_ids", []))
        if not question_ids:
            continue
        missing = [evidence_id for evidence_id in question_ids if evidence_id not in by_id]
        if missing:
            raise ValueError(f"missing question evidence: {missing}")
        first_position = min(positions[evidence_id] for evidence_id in question_ids)
        interviewer_speaker = str(by_id[question_ids[0]].get("speaker", ""))
        start = max(0, first_position - args.preceding_turns)
        window: list[dict[str, str]] = []
        for turn in evidence[start:first_position]:
            role = "interviewer" if str(turn.get("speaker", "")) == interviewer_speaker else "candidate_or_other"
            window.append(
                {
                    "transcript_evidence_id": str(turn.get("transcript_evidence_id", "")),
                    "role": role,
                    "text": str(turn.get("text", "")),
                }
            )
        questions.append(
            {
                "question_id": item.get("question_id", ""),
                "direct_question_evidence_ids": question_ids,
                "preceding_window": window,
            }
        )

    result = {
        "schema_version": "1.0",
        "case_id": qa_doc.get("case_id", ""),
        "source_qa_items_sha256": sha256(args.qa_items),
        "source_transcript_evidence_sha256": sha256(args.transcript_evidence),
        "boundary_notice": (
            "This is a context-extraction-only input. Candidate turns may appear only to infer a neutral "
            "interviewer transition. It is forbidden in answer-spec, diagnosis, and reference-answer generation."
        ),
        "questions": questions,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


if __name__ == "__main__":
    main()
