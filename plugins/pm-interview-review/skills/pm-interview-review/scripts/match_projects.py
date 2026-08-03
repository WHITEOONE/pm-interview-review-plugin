from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any


REQUIRED_PROJECT_FIELDS = {
    "project_id",
    "track_id",
    "track_name",
    "project_order",
    "project_name",
    "aliases",
    "signals",
    "documents",
    "context_project_ids",
    "context_documents",
    "summary",
    "status",
}

SIGNAL_WEIGHTS = {
    "project_name": 12.0,
    "aliases": 8.0,
    "feature": 4.0,
    "metric": 4.0,
    "business": 1.5,
}


def read_text(path: Path) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"无法识别文本编码：{path}")


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).lower()
    return re.sub(r"[\W_]+", "", value, flags=re.UNICODE)


def load_catalog(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def validate_catalog(
    catalog: dict[str, Any],
    *,
    check_files: bool = True,
) -> list[str]:
    errors: list[str] = []
    cohorts = catalog.get("cohorts")
    if not isinstance(cohorts, list) or not cohorts:
        return ["catalog.cohorts必须是非空数组"]

    cohort_ids: set[str] = set()
    project_ids: set[str] = set()
    referenced_context_ids: list[tuple[str, str]] = []

    for cohort in cohorts:
        cohort_id = str(cohort.get("cohort_id", "")).strip()
        if not cohort_id:
            errors.append("存在缺少cohort_id的期数")
            continue
        if cohort_id in cohort_ids:
            errors.append(f"cohort_id重复：{cohort_id}")
        cohort_ids.add(cohort_id)

        root_value = str(cohort.get("courseware_root", "")).strip()
        if check_files and (not root_value or not Path(root_value).is_dir()):
            errors.append(f"{cohort_id}课件目录不存在：{root_value}")

        projects = cohort.get("projects")
        if not isinstance(projects, list) or not projects:
            errors.append(f"{cohort_id}没有projects")
            continue

        for project in projects:
            project_id = str(project.get("project_id", "")).strip()
            missing = sorted(REQUIRED_PROJECT_FIELDS - set(project))
            if missing:
                errors.append(
                    f"{cohort_id}/{project_id or '<missing>'}缺少字段："
                    + ", ".join(missing)
                )
            if not project_id:
                errors.append(f"{cohort_id}存在缺少project_id的项目")
                continue
            if project_id in project_ids:
                errors.append(f"project_id重复：{project_id}")
            project_ids.add(project_id)

            signals = project.get("signals", {})
            for group in ("business", "feature", "metric"):
                if not isinstance(signals.get(group), list):
                    errors.append(f"{project_id}.signals.{group}必须是数组")

            for context_id in project.get("context_project_ids", []):
                referenced_context_ids.append((project_id, str(context_id)))

            if check_files:
                for field in ("documents", "context_documents"):
                    for value in project.get(field, []):
                        if not Path(str(value)).is_file():
                            errors.append(
                                f"{project_id}.{field}文件不存在：{value}"
                            )

    for project_id, context_id in referenced_context_ids:
        if context_id not in project_ids:
            errors.append(
                f"{project_id}引用了不存在的context_project_id：{context_id}"
            )
    return errors


def get_cohort(
    catalog: dict[str, Any],
    cohort_id: str,
) -> dict[str, Any]:
    wanted = normalize(cohort_id)
    for cohort in catalog["cohorts"]:
        aliases = [
            str(cohort.get("cohort_id", "")),
            str(cohort.get("display_name", "")),
        ]
        if any(normalize(alias) == wanted for alias in aliases):
            return cohort
    available = ", ".join(
        str(item.get("cohort_id", "")) for item in catalog["cohorts"]
    )
    raise ValueError(f"未找到期数{cohort_id}。当前期数：{available}")


def build_signal_map(project: dict[str, Any]) -> dict[str, dict[str, Any]]:
    values: list[tuple[str, str, float]] = [
        (
            str(project["project_name"]),
            "project_name",
            SIGNAL_WEIGHTS["project_name"],
        )
    ]
    values.extend(
        (str(item), "alias", SIGNAL_WEIGHTS["aliases"])
        for item in project.get("aliases", [])
    )
    for group in ("feature", "metric", "business"):
        values.extend(
            (str(item), group, SIGNAL_WEIGHTS[group])
            for item in project.get("signals", {}).get(group, [])
        )

    signal_map: dict[str, dict[str, Any]] = {}
    for phrase, group, weight in values:
        key = normalize(phrase)
        if len(key) < 2:
            continue
        previous = signal_map.get(key)
        if previous is None or float(previous["weight"]) < weight:
            signal_map[key] = {
                "phrase": phrase,
                "group": group,
                "weight": weight,
            }
    return signal_map


def score_project(project: dict[str, Any], text: str) -> dict[str, Any]:
    normalized_text = normalize(text)
    matches: list[dict[str, Any]] = []
    total_score = 0.0
    total_occurrences = 0

    for key, signal in build_signal_map(project).items():
        occurrences = normalized_text.count(key)
        if occurrences == 0:
            continue
        occurrence_factor = 1.0 + min(occurrences - 1, 2) * 0.2
        score = round(float(signal["weight"]) * occurrence_factor, 2)
        total_score += score
        total_occurrences += occurrences
        matches.append(
            {
                "phrase": signal["phrase"],
                "group": signal["group"],
                "occurrences": occurrences,
                "score": score,
            }
        )

    matches.sort(key=lambda item: (-float(item["score"]), str(item["phrase"])))
    distinctive_matches = [
        item
        for item in matches
        if item["group"] in {"project_name", "alias", "feature", "metric"}
    ]
    distinctive_groups = {str(item["group"]) for item in distinctive_matches}
    has_name_or_alias = any(
        item["group"] in {"project_name", "alias"} for item in matches
    )

    if (
        len(distinctive_matches) >= 3
        or (
            len(distinctive_matches) >= 2
            and total_occurrences >= 3
            and len(distinctive_groups) >= 2
        )
    ):
        match_level = "substantive"
    elif has_name_or_alias or len(distinctive_matches) >= 1:
        match_level = "mentioned_only"
    else:
        match_level = "not_matched"

    if len(distinctive_matches) >= 3 and total_score >= 16:
        confidence = "high"
    elif distinctive_matches and total_score >= 8:
        confidence = "medium"
    else:
        confidence = "low"

    return {
        "project_id": project["project_id"],
        "project_name": project["project_name"],
        "track_id": project["track_id"],
        "track_name": project["track_name"],
        "score": round(total_score, 2),
        "confidence": confidence,
        "match_level": match_level,
        "matched_signals": matches,
        "documents": project["documents"],
        "context_documents": project["context_documents"],
    }


def match_projects(
    catalog: dict[str, Any],
    cohort_id: str,
    text: str,
    *,
    top_k: int = 4,
) -> dict[str, Any]:
    cohort = get_cohort(catalog, cohort_id)
    scored = [
        score_project(project, text)
        for project in cohort.get("projects", [])
    ]
    scored.sort(key=lambda item: (-float(item["score"]), str(item["project_id"])))

    matched = [
        item
        for item in scored
        if item["match_level"] in {"substantive", "mentioned_only"}
        and float(item["score"]) >= 4
    ]
    analysis_ids = [
        str(item["project_id"])
        for item in matched
        if item["match_level"] == "substantive"
    ]
    mentioned_ids = [
        str(item["project_id"])
        for item in matched
        if item["match_level"] == "mentioned_only"
    ]
    matched_ids = [str(item["project_id"]) for item in matched]

    load_plan = []
    seen_documents: set[str] = set()
    for item in matched:
        if item["project_id"] not in analysis_ids:
            continue
        primary = [
            value
            for value in item["documents"]
            if value not in seen_documents
        ]
        seen_documents.update(primary)
        context = [
            value
            for value in item["context_documents"]
            if value not in seen_documents
        ]
        seen_documents.update(context)
        load_plan.append(
            {
                "project_id": item["project_id"],
                "primary_documents": primary,
                "context_documents": context,
            }
        )

    if analysis_ids:
        selection_status = "selected"
    elif mentioned_ids:
        selection_status = "selected"
    elif any(float(item["score"]) > 0 for item in scored):
        selection_status = "project_unresolved"
    else:
        selection_status = "generic_only"

    return {
        "schema_version": "1.0",
        "cohort_id": cohort["cohort_id"],
        "selection_status": selection_status,
        "matched_project_ids": matched_ids,
        "analysis_project_ids": analysis_ids,
        "mentioned_only_project_ids": mentioned_ids,
        "load_project_ids": analysis_ids,
        "document_load_plan": load_plan,
        "candidates": scored[:top_k],
        "note": (
            "这是确定性关键词预匹配结果。正式选择仍需按"
            "prompts/01_course_locator_v002.md核对语义和证据上下文。"
        ),
    }


def run_eval_cases(
    catalog: dict[str, Any],
    eval_path: Path,
) -> dict[str, Any]:
    payload = json.loads(eval_path.read_text(encoding="utf-8-sig"))
    results = []
    all_passed = True
    for case in payload.get("cases", []):
        result = match_projects(
            catalog,
            str(case["cohort_id"]),
            str(case["text"]),
            top_k=8,
        )
        expected_analysis = set(case.get("expected_analysis_project_ids", []))
        expected_mentioned = set(case.get("expected_mentioned_only_project_ids", []))
        actual_analysis = set(result["analysis_project_ids"])
        actual_mentioned = set(result["mentioned_only_project_ids"])
        passed = (
            actual_analysis == expected_analysis
            and actual_mentioned == expected_mentioned
        )
        all_passed = all_passed and passed
        results.append(
            {
                "id": case["id"],
                "passed": passed,
                "expected_analysis_project_ids": sorted(expected_analysis),
                "actual_analysis_project_ids": sorted(actual_analysis),
                "expected_mentioned_only_project_ids": sorted(expected_mentioned),
                "actual_mentioned_only_project_ids": sorted(actual_mentioned),
                "selection_status": result["selection_status"],
            }
        )
    return {"passed": all_passed, "results": results}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="按期数对简历或逐字稿做确定性项目候选预匹配。"
    )
    parser.add_argument(
        "--catalog",
        type=Path,
        default=Path("config/courseware_catalog.json"),
    )
    parser.add_argument("--cohort")
    parser.add_argument("--text")
    parser.add_argument("--text-file", type=Path)
    parser.add_argument("--resume-file", type=Path)
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--eval-file", type=Path)
    parser.add_argument(
        "--skip-file-check",
        action="store_true",
        help="只校验结构，不校验课件文件是否存在。",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    catalog = load_catalog(args.catalog)
    errors = validate_catalog(
        catalog,
        check_files=not args.skip_file_check,
    )
    if errors:
        print(
            json.dumps(
                {"valid": False, "errors": errors},
                ensure_ascii=False,
                indent=2,
            )
        )
        raise SystemExit(1)

    if args.validate_only:
        project_count = sum(
            len(cohort.get("projects", []))
            for cohort in catalog["cohorts"]
        )
        print(
            json.dumps(
                {
                    "valid": True,
                    "cohort_count": len(catalog["cohorts"]),
                    "project_count": project_count,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    if args.eval_file:
        evaluation = run_eval_cases(catalog, args.eval_file)
        print(json.dumps(evaluation, ensure_ascii=False, indent=2))
        if not evaluation["passed"]:
            raise SystemExit(1)
        return

    if not args.cohort:
        raise SystemExit("匹配模式必须提供--cohort")
    text_parts = [args.text or ""]
    for path in (args.text_file, args.resume_file):
        if path is not None:
            if not path.is_file():
                raise SystemExit(f"输入文件不存在：{path}")
            text_parts.append(read_text(path))
    combined_text = "\n".join(part for part in text_parts if part.strip())
    if not combined_text:
        raise SystemExit("必须通过--text、--text-file或--resume-file提供内容")

    result = match_projects(
        catalog,
        args.cohort,
        combined_text,
        top_k=max(1, args.top_k),
    )
    serialized = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(serialized, encoding="utf-8")
    else:
        sys.stdout.write(serialized)


if __name__ == "__main__":
    main()



