from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


REQUIRED_TOP_LEVEL = {"schema_version", "case_id", "mining_prompt_version", "candidate_chains"}
REQUIRED_CHAIN_FIELDS = {
    "chain_id",
    "project_id",
    "source_question_ids",
    "source_transcript_evidence_ids",
    "direction",
    "main_question",
    "follow_up_path",
    "trigger_condition",
    "interviewer_intent",
    "evidence_sought",
    "stop_condition",
    "domain_modules",
    "genericity",
    "candidate_strategy_title",
    "intent_confidence",
    "bank_status",
    "teacher_review_required",
}
REQUIRED_CHAIN_FIELDS_V11 = REQUIRED_CHAIN_FIELDS | {
    "question_package_ids",
    "discussion_anchor",
    "question_nodes",
}
VALID_GENERICITY = {"generalizable", "direction_specific", "company_specific", "uncertain"}
REQUIRED_NODE_FIELDS = {
    "node_id",
    "question_id",
    "question_package_id",
    "literal_question",
    "direct_task_ids",
    "interviewer_move",
    "context_evidence_ids",
    "interviewer_intent",
    "intent_confidence",
}


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def validate(data: dict[str, Any]) -> list[dict[str, Any]]:
    missing = REQUIRED_TOP_LEVEL - data.keys()
    if missing:
        raise ValueError(f"question-chain artifact missing top-level fields: {sorted(missing)}")
    schema_version = data["schema_version"]
    if schema_version not in {"1.0", "1.1"}:
        raise ValueError("unsupported question-chain schema_version")
    if not isinstance(data["candidate_chains"], list):
        raise ValueError("candidate_chains must be an array")

    case_id = str(data["case_id"]).strip()
    if not case_id:
        raise ValueError("case_id cannot be empty")

    chain_ids: set[str] = set()
    normalized: list[dict[str, Any]] = []
    for raw_chain in data["candidate_chains"]:
        if not isinstance(raw_chain, dict):
            raise ValueError("every candidate chain must be an object")
        required_fields = REQUIRED_CHAIN_FIELDS_V11 if schema_version == "1.1" else REQUIRED_CHAIN_FIELDS
        missing_fields = required_fields - raw_chain.keys()
        if missing_fields:
            raise ValueError(f"candidate chain missing fields: {sorted(missing_fields)}")

        chain_id = str(raw_chain["chain_id"]).strip()
        if not chain_id:
            raise ValueError("chain_id cannot be empty")
        if chain_id in chain_ids:
            raise ValueError(f"duplicate chain_id in artifact: {chain_id}")
        chain_ids.add(chain_id)

        direction = raw_chain["direction"]
        if not isinstance(direction, dict) or not str(direction.get("primary_direction", "")).strip():
            raise ValueError(f"{chain_id}: direction.primary_direction is required")
        if raw_chain["genericity"] not in VALID_GENERICITY:
            raise ValueError(f"{chain_id}: invalid genericity {raw_chain['genericity']!r}")
        if raw_chain["bank_status"] != "candidate":
            raise ValueError(f"{chain_id}: raw mined chains must have bank_status='candidate'")
        if raw_chain["teacher_review_required"] is not True:
            raise ValueError(f"{chain_id}: teacher_review_required must be true")
        for list_field in (
            "source_question_ids",
            "source_transcript_evidence_ids",
            "follow_up_path",
            "evidence_sought",
            "domain_modules",
        ):
            if not isinstance(raw_chain[list_field], list):
                raise ValueError(f"{chain_id}: {list_field} must be an array")

        if schema_version == "1.1":
            if not isinstance(raw_chain["question_package_ids"], list) or not raw_chain["question_package_ids"]:
                raise ValueError(f"{chain_id}: question_package_ids must be a non-empty array")
            if not str(raw_chain["discussion_anchor"]).strip():
                raise ValueError(f"{chain_id}: discussion_anchor is required")
            nodes = raw_chain["question_nodes"]
            if not isinstance(nodes, list) or not nodes:
                raise ValueError(f"{chain_id}: question_nodes must be a non-empty array")
            source_question_ids = {str(value) for value in raw_chain["source_question_ids"]}
            node_ids: set[str] = set()
            for node in nodes:
                if not isinstance(node, dict):
                    raise ValueError(f"{chain_id}: every question_node must be an object")
                missing_node_fields = REQUIRED_NODE_FIELDS - node.keys()
                if missing_node_fields:
                    raise ValueError(f"{chain_id}: question_node missing fields: {sorted(missing_node_fields)}")
                node_id = str(node["node_id"]).strip()
                if not node_id or node_id in node_ids:
                    raise ValueError(f"{chain_id}: question_node node_id is empty or duplicated")
                node_ids.add(node_id)
                if str(node["question_id"]) not in source_question_ids:
                    raise ValueError(f"{chain_id}: question_node question_id is not a source_question_id")
                for node_list_field in ("direct_task_ids", "context_evidence_ids"):
                    if not isinstance(node[node_list_field], list) or not node[node_list_field]:
                        raise ValueError(f"{chain_id}: question_node {node_list_field} must be a non-empty array")
                if not str(node["literal_question"]).strip() or not str(node["interviewer_intent"]).strip():
                    raise ValueError(f"{chain_id}: question_node text fields cannot be empty")

        normalized.append({"case_id": case_id, "mining_prompt_version": data["mining_prompt_version"], **raw_chain})
    return normalized


def read_jsonl_ids(path: Path, key: str) -> set[str]:
    if not path.exists():
        return set()
    ids: set[str] = set()
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSONL in {path} line {line_no}: {exc}") from exc
        if isinstance(item, dict) and key in item:
            ids.add(str(item[key]))
    return ids


def append_jsonl(path: Path, items: list[dict[str, Any]]) -> None:
    if not items:
        return
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        for item in items:
            handle.write(json.dumps(item, ensure_ascii=False, sort_keys=True))
            handle.write("\n")


def write_to_bank(chains: list[dict[str, Any]], bank_dir: Path, dry_run: bool) -> tuple[int, int]:
    occurrences_path = bank_dir / "occurrences.jsonl"
    review_queue_path = bank_dir / "review_queue.jsonl"
    seen_chain_ids = read_jsonl_ids(occurrences_path, "chain_id")
    new_chains = [chain for chain in chains if chain["chain_id"] not in seen_chain_ids]

    review_seen = read_jsonl_ids(review_queue_path, "source_chain_id")
    review_items = []
    for chain in new_chains:
        if chain["chain_id"] in review_seen:
            continue
        review_items.append(
            {
                "review_item_id": f"RQC-{chain['chain_id']}",
                "source_chain_id": chain["chain_id"],
                "case_id": chain["case_id"],
                "candidate_strategy_title": chain["candidate_strategy_title"],
                "primary_direction": chain["direction"]["primary_direction"],
                "genericity": chain["genericity"],
                "discussion_anchor": chain.get("discussion_anchor", ""),
                "main_question": chain["main_question"],
                "interviewer_intent": chain["interviewer_intent"],
                "source_question_ids": chain["source_question_ids"],
                "source_transcript_evidence_ids": chain["source_transcript_evidence_ids"],
                "question_nodes": chain.get("question_nodes", []),
                "status": "pending",
                "review_reason": "自动挖掘的真实面试官提问逻辑，需确认方向归属、通用性和是否与既有策略合并。",
            }
        )

    if not dry_run:
        bank_dir.mkdir(parents=True, exist_ok=True)
        append_jsonl(occurrences_path, new_chains)
        append_jsonl(review_queue_path, review_items)
    return len(new_chains), len(review_items)


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate and append interviewer question-chain candidates to the internal review queue.")
    parser.add_argument("--input", required=True, type=Path, help="Path to 09_interviewer_question_chains.json")
    parser.add_argument("--bank-dir", default=Path("interviewer_bank"), type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    chains = validate(load_json(args.input))
    occurrences_added, review_items_added = write_to_bank(chains, args.bank_dir, args.dry_run)
    action = "validated" if args.dry_run else "appended"
    print(
        json.dumps(
            {
                "status": action,
                "input": str(args.input),
                "occurrences_added": occurrences_added,
                "review_queue_items_added": review_items_added,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
