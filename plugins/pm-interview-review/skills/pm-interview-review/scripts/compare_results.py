from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def load_result(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data.get("findings"), list):
        raise ValueError(f"{path} does not contain a findings array")
    return data


def finding_key(finding: dict[str, Any]) -> tuple[str, tuple[str, ...], str]:
    project_id = str(finding.get("project_id", ""))
    question_ids = tuple(sorted(str(item) for item in finding.get("question_ids", [])))
    category = str(finding.get("category", ""))
    return project_id, question_ids, category


def label(key: tuple[str, tuple[str, ...], str]) -> str:
    project_id, question_ids, category = key
    questions = ", ".join(question_ids) if question_ids else "无问题编号"
    return f"{project_id or '通用'} / {questions} / {category or '未分类'}"


def compare(old: dict[str, Any], new: dict[str, Any]) -> str:
    old_map = {finding_key(item): item for item in old["findings"]}
    new_map = {finding_key(item): item for item in new["findings"]}

    added = sorted(new_map.keys() - old_map.keys())
    removed = sorted(old_map.keys() - new_map.keys())
    shared = sorted(old_map.keys() & new_map.keys())
    changed: list[tuple[tuple[str, tuple[str, ...], str], list[str]]] = []

    for key in shared:
        changes: list[str] = []
        for field in ("status", "severity", "confidence", "diagnosis"):
            old_value = old_map[key].get(field)
            new_value = new_map[key].get(field)
            if old_value != new_value:
                changes.append(f"{field}: `{old_value}` → `{new_value}`")
        if changes:
            changed.append((key, changes))

    lines = [
        "# 面试分析Prompt版本差异",
        "",
        f"- 旧版本：{old.get('analysis_prompt_version', 'unknown')}",
        f"- 新版本：{new.get('analysis_prompt_version', 'unknown')}",
        f"- 新增问题：{len(added)}",
        f"- 消失问题：{len(removed)}",
        f"- 发生变化：{len(changed)}",
        "",
        "## 新增问题",
        "",
    ]
    lines.extend(f"- {label(key)}" for key in added)
    if not added:
        lines.append("- 无")

    lines.extend(["", "## 消失问题", ""])
    lines.extend(f"- {label(key)}" for key in removed)
    if not removed:
        lines.append("- 无")

    lines.extend(["", "## 类型、严重程度或诊断变化", ""])
    for key, changes in changed:
        lines.append(f"### {label(key)}")
        lines.append("")
        lines.extend(f"- {change}" for change in changes)
        lines.append("")
    if not changed:
        lines.append("- 无")

    lines.extend(
        [
            "",
            "## 人工复核提示",
            "",
            "- 新增或消失不自动等于改善；请结合老师基准判断是否为召回提升或误报。",
            "- 严重程度下降不自动等于改善；请确认是否仍准确反映面试风险。",
            "- 建议结合对应质检结果后再决定是否启用新Prompt。",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare two interview analysis results.")
    parser.add_argument("old", type=Path)
    parser.add_argument("new", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    report = compare(load_result(args.old), load_result(args.new))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()




