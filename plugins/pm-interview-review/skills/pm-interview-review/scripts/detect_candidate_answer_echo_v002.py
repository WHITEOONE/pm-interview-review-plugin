"""V26 out-of-band firewall for literal and contextual candidate-answer echoes.

This detector is deliberately conservative.  It blocks clear candidate-exclusive
context leakage and asks an isolated semantic validator to review weaker overlap.
It never returns candidate text to the answer generator.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


CONTRAST = re.compile(r"(?:我|我们)(?:并)?(?:不|没|没有|不会|无需|不用)|不是简单|而非|并非|不要像|不能只|不只(?:看|按|做|用)", re.I)
DOMAIN_HINT = re.compile(r"项目|实习|公司|产品|客服|订单|推荐|搜索|广告|金融|医疗|安全|风控|用户|转人工|模型|算法|提示词|数据", re.I)
NUMBER_OR_LATIN = re.compile(r"\d|[A-Za-z]{3,}")


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def compact(text: str) -> str:
    return re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", text)


def phrases(text: str, minimum: int = 5, maximum: int = 12) -> set[str]:
    value = compact(text)
    output: set[str] = set()
    for width in range(minimum, min(maximum, len(value)) + 1):
        for index in range(len(value) - width + 1):
            output.add(value[index:index + width])
    return output


def candidate_text(spec: dict[str, Any], qa_by_id: dict[str, Any], evidence: dict[str, str]) -> str:
    return "".join(
        evidence.get(evidence_id, "")
        for question_id in spec.get("question_ids", [])
        for evidence_id in qa_by_id.get(question_id, {}).get("answer_evidence_ids", [])
    )


def question_text(spec: dict[str, Any], qa_by_id: dict[str, Any], evidence: dict[str, str]) -> str:
    return "".join(
        evidence.get(evidence_id, "")
        for question_id in spec.get("question_ids", [])
        for evidence_id in qa_by_id.get(question_id, {}).get("question_evidence_ids", [])
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Detect V26 candidate-answer echoes after generation.")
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
        reference = str(answer.get("reference_answer", ""))
        candidate = candidate_text(spec, qa_by_id, evidence)
        question = question_text(spec, qa_by_id, evidence)
        shared = sorted((phrases(candidate) - phrases(question)) & phrases(reference), key=len, reverse=True)
        shared = [phrase for phrase in shared if len(phrase) >= 5][:20]
        strong = [phrase for phrase in shared if DOMAIN_HINT.search(phrase) or NUMBER_OR_LATIN.search(phrase)]
        generic_open = spec.get("question_scope") == "generic_capability" and spec.get("project_reference_policy") == "forbidden"
        first_two = "。".join(re.split(r"[。！？!?]", reference)[:2])
        issues: list[str] = []
        if generic_open and strong:
            issues.append("candidate_exclusive_context_in_generic_open_answer")
        if CONTRAST.search(first_two) and shared:
            issues.append("candidate_answer_repair_language_with_shared_anchor")
        checks.append(
            {
                "finding_id": answer.get("finding_id", ""),
                "answer_spec_id": answer.get("answer_spec_id", ""),
                "status": "rewrite_required" if issues else "pass",
                "candidate_content_returned_to_generator": False,
                "shared_candidate_exclusive_phrases": shared,
                "strong_contextual_echoes": strong,
                "semantic_review_required": bool(shared) and not bool(issues),
                "issues": issues,
                "rewrite_instruction": "仅依据脱敏答题卡，以中性判断框架从零作答；不要带入题干未授权的项目、行业、案例、数字或个人立场。" if issues else "",
            }
        )

    overall = "pass" if all(item["status"] == "pass" for item in checks) else "rewrite_required"
    result = {"schema_version": "2.0", "mode": "candidate_semantic_echo_firewall", "status": overall, "checks": checks}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    if overall != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
