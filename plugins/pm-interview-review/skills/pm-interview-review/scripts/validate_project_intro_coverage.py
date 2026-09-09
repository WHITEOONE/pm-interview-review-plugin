"""Flag likely project-introduction questions omitted from QA items.

The script is intentionally conservative: it identifies only interviewer turns that
combine a project/experience cue with an invitation to introduce or explain it.
It returns review-required rather than silently treating keyword matches as facts.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


INTRO_PATTERN = re.compile(
    r"(?:介绍|串一下|讲讲|说说|怎么处理|怎么做|做了什么).{0,30}"
    r"(?:项目|经历|策略|这段|这个|业务)|"
    r"(?:项目|经历|策略|这段|这个|业务).{0,30}(?:介绍|串一下|讲讲|说说|怎么处理|怎么做|做了什么)"
)
QUESTION_ENDING = re.compile(r"(?:[？?]|(?:吗|呢|吧))[。！？!?]?$" )


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def item_question_ids(item: dict) -> set[str]:
    return set(
        item.get("question_evidence_ids", [])
        or item.get("transcript_evidence_ids", [])
        or item.get("evidence_ids", [])
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate project introduction QA coverage.")
    parser.add_argument("--qa-items", type=Path, required=True)
    parser.add_argument("--transcript-evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    qa_doc = load_json(args.qa_items)
    evidence = load_json(args.transcript_evidence)
    covered_ids = set().union(*(item_question_ids(item) for item in qa_doc.get("qa_items", [])))
    candidate_turns = []

    for turn in evidence:
        text = turn.get("text", "")
        evidence_id = turn.get("transcript_evidence_id", "")
        if INTRO_PATTERN.search(text) and QUESTION_ENDING.search(text.strip()):
            candidate_turns.append(
                {
                    "evidence_id": evidence_id,
                    "text": text,
                    "covered_by_qa_item": evidence_id in covered_ids,
                }
            )

    missing = [turn for turn in candidate_turns if not turn["covered_by_qa_item"]]
    result = {
        "schema_version": "1.0",
        "mode": "project_introduction_coverage",
        "status": "pass" if not missing else "rewrite_required",
        "potential_project_introduction_turns": candidate_turns,
        "detection_scope": "只扫描带明确疑问结尾的项目介绍邀请；结果为待复核线索，不以说话人编号直接判定角色。",
        "missing_from_qa_items": missing,
        "rewrite_instruction": (
            "为每个遗漏的开场项目邀请新增独立 project_introduction 问答；"
            "连续收集到下一道实质问题前的候选人回答后再进入诊断。"
            if missing
            else ""
        ),
    }
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


if __name__ == "__main__":
    main()
