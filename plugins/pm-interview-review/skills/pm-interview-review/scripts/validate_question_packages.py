"""Validate evidence order and structural completeness of question packages."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


VALID_FORMS = {
    "interviewer_initiated_case",
    "interviewer_initiated_project_probe",
    "follow_up",
    "generic_capability",
    "behavioral",
    "motivation",
    "reverse_question",
    "unknown",
}
VALID_TRIGGER_KINDS = {
    "interviewer_initiated_case",
    "interviewer_initiated_project_probe",
    "candidate_preceding_answer",
    "role_context",
    "unknown",
}
VALID_CONFIDENCE = {"high", "medium", "low"}
REQUIRED_FIELDS = {
    "question_package_id",
    "question_id",
    "question_form",
    "question_opening_evidence_ids",
    "question_clarification_evidence_ids",
    "question_formulation_cutoff_evidence_id",
    "literal_question",
    "interviewer_given_context",
    "context_evidence_ids",
    "resolved_referents",
    "direct_tasks",
    "why_asked_now",
    "interviewer_intent",
    "intent_confidence",
    "project_reference_policy",
    "notes",
}


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def ids(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value]


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate question-package evidence boundaries.")
    parser.add_argument("--packages", required=True, type=Path)
    parser.add_argument("--transcript-evidence", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    package_doc = read_json(args.packages)
    evidence_doc = read_json(args.transcript_evidence)
    evidence_order = {
        str(item.get("transcript_evidence_id")): index
        for index, item in enumerate(evidence_doc)
        if isinstance(item, dict) and item.get("transcript_evidence_id")
    }
    issues: list[dict[str, str]] = []
    packages = package_doc.get("question_packages", [])
    if package_doc.get("schema_version") != "1.0":
        issues.append({"question_package_id": "", "message": "Unsupported schema_version."})
    if not isinstance(packages, list):
        issues.append({"question_package_id": "", "message": "question_packages must be an array."})
        packages = []

    package_ids: set[str] = set()
    for package in packages:
        if not isinstance(package, dict):
            issues.append({"question_package_id": "", "message": "Every package must be an object."})
            continue
        package_id = str(package.get("question_package_id", ""))
        missing = REQUIRED_FIELDS - package.keys()
        if missing:
            issues.append({"question_package_id": package_id, "message": f"Missing fields: {sorted(missing)}"})
            continue
        if not package_id or package_id in package_ids:
            issues.append({"question_package_id": package_id, "message": "Package ID is empty or duplicated."})
        package_ids.add(package_id)
        if package["question_form"] not in VALID_FORMS:
            issues.append({"question_package_id": package_id, "message": "Invalid question_form."})
        if package["intent_confidence"] not in VALID_CONFIDENCE:
            issues.append({"question_package_id": package_id, "message": "Invalid intent_confidence."})

        opening = ids(package["question_opening_evidence_ids"])
        clarification = ids(package["question_clarification_evidence_ids"])
        context_ids = ids(package["context_evidence_ids"])
        cutoff = str(package["question_formulation_cutoff_evidence_id"])
        all_references = opening + clarification + context_ids + [cutoff]
        unknown = [evidence_id for evidence_id in all_references if evidence_id not in evidence_order]
        if unknown:
            issues.append({"question_package_id": package_id, "message": f"Unknown evidence IDs: {sorted(set(unknown))}"})
            continue
        if not opening:
            issues.append({"question_package_id": package_id, "message": "Question opening evidence is required."})
        if not cutoff:
            issues.append({"question_package_id": package_id, "message": "Question formulation cutoff is required."})
            continue
        cutoff_index = evidence_order[cutoff]
        if any(evidence_order[evidence_id] >= cutoff_index for evidence_id in opening + clarification + context_ids):
            issues.append(
                {
                    "question_package_id": package_id,
                    "message": "Question-formulation context must occur before the substantive-answer cutoff.",
                }
            )

        tasks = package["direct_tasks"]
        if not isinstance(tasks, list) or not tasks:
            issues.append({"question_package_id": package_id, "message": "At least one direct task is required."})
        else:
            for task in tasks:
                if not isinstance(task, dict) or not str(task.get("task", "")).strip():
                    issues.append({"question_package_id": package_id, "message": "Every direct task needs task text."})
                    continue
                task_evidence = ids(task.get("evidence_ids"))
                if not task_evidence:
                    issues.append({"question_package_id": package_id, "message": "Every direct task needs source evidence."})
                elif any(evidence_id not in opening + clarification for evidence_id in task_evidence):
                    issues.append(
                        {
                            "question_package_id": package_id,
                            "message": "Direct-task evidence must come from the question or its clarification.",
                        }
                    )

        why = package["why_asked_now"]
        if not isinstance(why, dict) or why.get("kind") not in VALID_TRIGGER_KINDS:
            issues.append({"question_package_id": package_id, "message": "Invalid why_asked_now.kind."})
            continue
        why_ids = ids(why.get("evidence_ids"))
        if any(evidence_id not in evidence_order for evidence_id in why_ids):
            issues.append({"question_package_id": package_id, "message": "why_asked_now references unknown evidence."})
        if why.get("kind") == "candidate_preceding_answer":
            first_opening = min(evidence_order[evidence_id] for evidence_id in opening)
            if any(evidence_order[evidence_id] >= first_opening for evidence_id in why_ids if evidence_id in evidence_order):
                issues.append(
                    {
                        "question_package_id": package_id,
                        "message": "candidate_preceding_answer may only cite turns before this question opens.",
                    }
                )
        if why.get("kind") == "interviewer_initiated_case" and any(
            evidence_order[evidence_id] >= cutoff_index for evidence_id in why_ids if evidence_id in evidence_order
        ):
            issues.append(
                {
                    "question_package_id": package_id,
                    "message": "An interviewer-initiated case cannot use post-answer evidence as its trigger.",
                }
            )

    result = {
        "schema_version": "1.0",
        "status": "passed" if not issues else "rewrite_required",
        "packages_checked": len(packages),
        "issues": issues,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps(result, ensure_ascii=False))
    if issues:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
