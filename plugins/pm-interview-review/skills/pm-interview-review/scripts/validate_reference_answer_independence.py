"""Deterministic V22 firewall for answers that sound like a repair to an old answer."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any


FIRST_RESPONSE_REPAIR = re.compile(
    r"(?:我|我们)(?:并)?(?:不|没|没有|不会|无需|不用)|不是简单|而非|并非|不要像|不能只|不只(?:看|按|做|用)",
    re.I,
)
META_LANGUAGE = re.compile(r"候选人|学生|刚才|前面回答|旧回答|老师|导师|mentor|课件|材料|答题", re.I)


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def first_sentence(text: str) -> str:
    cleaned = re.sub(r"^\s*[‘“\"']+", "", text.strip())
    return re.split(r"[。！？!?]", cleaned, maxsplit=1)[0].strip()


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate reference-answer dialogue independence.")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--answers", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    input_doc = read_json(args.input)
    answers_doc = read_json(args.answers)
    specs = {item.get("answer_spec_id"): item.get("answer_spec", {}) for item in input_doc.get("answers", [])}
    checks: list[dict[str, Any]] = []

    for answer in answers_doc.get("answers", []):
        text = str(answer.get("reference_answer", "")).strip()
        first = first_sentence(text)
        issues: list[str] = []
        if not text:
            issues.append("empty_reference_answer")
        if FIRST_RESPONSE_REPAIR.search(first):
            issues.append("first_sentence_repairs_an_unasked_prior_answer")
        if FIRST_RESPONSE_REPAIR.search(text):
            issues.append("contains_prior_answer_repair_language")
        if META_LANGUAGE.search(text):
            issues.append("contains_student_or_review_meta_language")
        spec = specs.get(answer.get("answer_spec_id"), {})
        if not spec:
            issues.append("missing_answer_spec")
        checks.append(
            {
                "finding_id": answer.get("finding_id", ""),
                "answer_spec_id": answer.get("answer_spec_id", ""),
                "status": "pass" if not issues else "rewrite_required",
                "first_sentence": first,
                "issues": issues,
                "rewrite_instruction": (
                    "从正向的业务机制或决策结论开始；不要回应题干未给出的旧方案、旧回答或评价。"
                    if issues else ""
                ),
            }
        )

    overall = "pass" if all(item["status"] == "pass" for item in checks) else "rewrite_required"
    result = {
        "schema_version": "1.0",
        "mode": "reference_answer_independence",
        "reference_answer_input_sha256": sha256(args.input),
        "reference_answers_sha256": sha256(args.answers),
        "status": overall,
        "answer_checks": checks,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    if overall != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
