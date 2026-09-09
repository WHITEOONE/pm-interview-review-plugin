"""Out-of-band release firewall for candidate-answer echoes.

This check may read transcript answers, but it is deliberately after generation.
It never returns candidate wording to the answer generator; it only emits a generic
rewrite instruction.  That preserves the generator's candidate-free input boundary.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


CONTRAST = re.compile(r"(?:我|我们)(?:并)?(?:不|没|没有|不会|无需|不用)|不是简单|而非|并非|不要像|不能只|不只(?:看|按|做|用)", re.I)


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def compact(text: str) -> str:
    return re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", text)


def grams(text: str, width: int = 2) -> set[str]:
    text = compact(text)
    return {text[index:index + width] for index in range(max(0, len(text) - width + 1))}


def main() -> None:
    parser = argparse.ArgumentParser(description="Detect candidate-answer echoes after generation.")
    parser.add_argument("--qa-items", required=True, type=Path)
    parser.add_argument("--transcript-evidence", required=True, type=Path)
    parser.add_argument("--reference-input", required=True, type=Path)
    parser.add_argument("--answers", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    qa_doc = read_json(args.qa_items)
    evidence_doc = read_json(args.transcript_evidence)
    input_doc = read_json(args.reference_input)
    answers_doc = read_json(args.answers)
    evidence = {item.get("transcript_evidence_id"): str(item.get("text", "")) for item in evidence_doc}
    qa_by_id = {item.get("question_id"): item for item in qa_doc.get("qa_items", [])}
    spec_by_finding = {item.get("finding_id"): item.get("answer_spec", {}) for item in input_doc.get("answers", [])}

    checks: list[dict[str, Any]] = []
    for answer in answers_doc.get("answers", []):
        spec = spec_by_finding.get(answer.get("finding_id"), {})
        answer_text = str(answer.get("reference_answer", ""))
        first_two = "。".join(re.split(r"[。！？!?]", answer_text)[:2])
        candidate_text = "".join(
            evidence.get(evidence_id, "")
            for question_id in spec.get("question_ids", [])
            for evidence_id in qa_by_id.get(question_id, {}).get("answer_evidence_ids", [])
        )
        question_text = "".join(
            evidence.get(evidence_id, "")
            for question_id in spec.get("question_ids", [])
            for evidence_id in qa_by_id.get(question_id, {}).get("question_evidence_ids", [])
        )
        shared = sorted((grams(candidate_text) - grams(question_text)) & grams(first_two))
        issue = bool(CONTRAST.search(first_two) and shared)
        checks.append(
            {
                "finding_id": answer.get("finding_id", ""),
                "answer_spec_id": answer.get("answer_spec_id", ""),
                "status": "rewrite_required" if issue else "pass",
                "candidate_content_returned_to_generator": False,
                "shared_candidate_exclusive_ngrams": shared[:12],
                "rewrite_instruction": (
                    "以正向的业务机制、特征或决策开头，不要围绕题干未给出的替代做法作否定式回应。"
                    if issue else ""
                ),
            }
        )

    status = "pass" if all(item["status"] == "pass" for item in checks) else "rewrite_required"
    result = {"schema_version": "1.0", "mode": "candidate_echo_firewall", "status": status, "checks": checks}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    if status != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
