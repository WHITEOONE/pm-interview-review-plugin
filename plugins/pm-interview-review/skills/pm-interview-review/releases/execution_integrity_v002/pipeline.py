"""Opt-in V27 single-agent execution checks. No model calls or bank writes."""
import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
from prepare_reference_answer_input_v003 import CONTEXT_SAFE_KEYS, SAFE_SPEC_KEYS
from validate_reference_answer_input import recursively_find_forbidden
from validate_answer_spec_purity_v002 import walk

STAGES = ("split", "packages", "context", "specs", "materials", "diagnosis", "answers", "review")
EXTRA = {"reasoning_operation", "answer_object", "direct_conclusion",
         "comparison_or_reasoning_axes", "required_proof", "delivery_order", "speech_mode"}
FEATURES = {"reasoning_operation": "introduce compare explain evaluate decide design recount",
            "speech_mode": "natural_project_narrative direct_comparison direct_explanation direct_judgment direct_design"}
TEXT_FIELDS = {"answer_target", "first_response_shape", "completion_test", "answer_object",
               "direct_conclusion", "question_scope", "project_reference_policy"}
LIST_FIELDS = {"comparison_or_reasoning_axes", "delivery_order", "required_proof", "answer_atoms"}


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(path):
    return path.read_text(encoding="utf-8-sig")


def load(path):
    return json.loads(read(path))


def save(path, doc):
    with path.open("x", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text(x):
    return isinstance(x, str) and bool(x.strip())


def index(rows, key, expected=None):
    check(isinstance(rows, list), f"expected list for {key}")
    result = {}
    for row in rows:
        check(isinstance(row, dict) and text(row.get(key)), f"missing {key}")
        ident = row[key]
        check(ident not in result, f"duplicate {key}: {ident}")
        result[ident] = row
    if expected is None:
        check(result, f"empty {key}")
    else:
        diff = set(result) ^ set(expected)
        check(not diff, f"coverage mismatch {key}: {sorted(diff)}")
    return result


def legacy(out, name, target, *args):
    """Run existing gates unchanged, including gates that only report failure in JSON."""
    dest = out / target
    argv = [sys.executable, "-B", "-X", "utf8", str(SCRIPTS / (name + ".py")), *map(str, args)]
    if target:
        argv += ["--output", str(dest)]
    p = subprocess.run(argv, capture_output=True, encoding="utf-8", timeout=45)
    check(p.returncode == 0, f"{name} rejected input: {(p.stderr or p.stdout)[-360:]}")
    result = load(dest) if target else json.loads(p.stdout)
    check(result.get("status", "pass") in {"pass", "passed"}, name + ": rewrite required")
    return result


def split(out, data, run):
    ev = index(data["evidence"], "transcript_evidence_id")
    order = {key: i for i, key in enumerate(ev)}
    doc = data["qa"]
    roles = doc["interviewer_speakers"]
    check(isinstance(roles, list) and roles and all(map(text, roles)), "verify interviewer speakers")
    speakers = {k for k, t in ev.items() if t["speaker"] in roles}
    qas = index(doc["qa_items"], "question_id")
    seen = set()
    windows = []
    answer_ids = set()
    for key, row in qas.items():
        q, a = row["question_evidence_ids"], row["answer_evidence_ids"]
        c = row.get("clarification_request_ids", [])
        check(q and a, key + ": missing question/answer; review required")
        for group in (q, a, c):
            check(group == sorted(set(group), key=order.get), key + ": duplicate/unordered turns")
        check(set(q) <= speakers and set(a+c) <= ev.keys()-speakers, key + ": speaker mismatch")
        check(not (seen & set(q)) and order[q[-1]] < order[a[0]], key + ": split follow-up")
        check(all(order[q[0]] < order[t] < order[q[-1]] for t in c), key + ": bad clarification")
        check(set(q+a+c) <= set(row["transcript_evidence_ids"]) <= ev.keys(), key + ": evidence")
        check(all(text(ev[t]["text"]) for t in q+a+c), key + ": empty text")
        parent = row.get("parent_question_id")
        check(not parent or (parent in qas and order[qas[parent]["question_evidence_ids"][0]] < order[q[0]]),
              key + ": invalid parent")
        seen.update(q)
        answer_ids.update(a)
        turns = [ev[t] for t in sorted(q+c, key=order.get)]
        prior = list(ev.values())[max(0, order[q[0]]-4):order[q[0]]]
        windows.append(dict(question_id=key, parent_question_id=parent, preceding_window=prior,
                            formulation_turns=turns, cutoff=a[0]))
    check(not any(set(x.get("clarification_request_ids", [])) & answer_ids for x in qas.values()),
          "substantive answer marked as clarification")
    excluded = index(doc.get("non_question_turns", []), "evidence_id", speakers-seen)
    check(all(text(x.get("reason")) for x in excluded.values()), "unaccounted interviewer turn")
    save(out/"qa.json", doc)
    save(out/"evidence.json", data["evidence"])
    save(out/"formation.json", windows)
    args = ("--qa-items", out/"qa.json", "--transcript-evidence", out/"evidence.json")
    legacy(out, "validate_project_intro_coverage", "intro.json", *args)
    return len(qas)


def packages(out, data, run):
    start = run/"split"
    rows = index(load(start/"qa.json")["qa_items"], "question_id")
    pk = index(data["question_packages"], "question_id", rows)
    evidence = index(load(start/"evidence.json"), "transcript_evidence_id")
    positions = list(evidence)
    for key, p in pk.items():
        cutoff = rows[key]["answer_evidence_ids"][0]
        before = set(positions[:positions.index(cutoff)])
        check(p["question_formulation_cutoff_evidence_id"] == cutoff, key + ": wrong cutoff")
        check(p["question_opening_evidence_ids"] + p["question_clarification_evidence_ids"]
              == rows[key]["question_evidence_ids"], key + ": wrong opening or confirmation")
        check(set(p["why_asked_now"]["evidence_ids"]) <= before, key + ": late trigger")
        for ref in p["resolved_referents"]:
            check(ref["evidence_ids"] and set(ref["evidence_ids"]) <= before, key + ": late referent")
        check(p["intent_confidence"] != "low" or text(p["notes"]), key + ": missing uncertainty")
        index(p["direct_tasks"], "task_id")
    save(out/"packages.json", data)
    legacy(out, "validate_question_packages", "package_check.json", "--packages", out/"packages.json",
           "--transcript-evidence", start/"evidence.json")
    args = ("--qa-items", start/"qa.json", "--transcript-evidence", start/"evidence.json")
    projection = legacy(out, "prepare_interviewer_only_questions", "raw_projection.json", *args)
    ctx = legacy(out, "prepare_dialogue_context_input", "prior.json", *args)
    questions = index(projection["questions"], "question_id", rows)
    for key, item in index(ctx["questions"], "question_id", rows).items():
        turns = questions[key]["interviewer_turns"]
        check([x["transcript_evidence_id"] for x in turns] == rows[key]["question_evidence_ids"],
              key + ": missing original")
        item["current_question_turns"] = turns
        questions[key].pop("topic", None)
        questions[key].pop("scope_hint", None)
        questions[key].pop("project_id", None)
        questions[key]["direct_tasks"] = [t["task"] for t in pk[key]["direct_tasks"]]
        questions[key]["intent_confidence"] = pk[key]["intent_confidence"]
    save(out/"projection.json", projection)
    save(out/"context_input.json", ctx)
    return len(rows)


def context(out, data, run):
    src = run/"packages/context_input.json"
    check(data["source_context_input_sha256"] == sha(src), "stale context")
    questions = index(load(src)["questions"], "question_id")
    for key, card in index(data["cards"], "question_id", questions).items():
        check(card["direct_question_evidence_ids"] == questions[key]["direct_question_evidence_ids"],
              key + ": wrong question")
    save(out/"cards.json", data)
    legacy(out, "validate_dialogue_context_cards", "context_check.json",
           "--context-input", src, "--context-cards", out/"cards.json")
    return len(questions)


def specs(out, data, run):
    ctx = run/"context"
    proj = run/"packages/projection.json"
    questions = index(load(proj)["questions"], "question_id")
    packs = index(load(run/"packages/packages.json")["question_packages"], "question_id")
    specs_by_id = index(data["answer_specs"], "answer_spec_id")
    covered = []
    for sid, s in specs_by_id.items():
        check(len(s["question_ids"]) == 1, sid + ": group only after assessment")
        key = s["question_ids"][0]
        covered.append(dict(question_id=key))
        direct = questions[key]["interviewer_turns"]
        check(s["interviewer_question"] == "\n".join(t["text"] for t in direct), key + ": original changed")
        check(all(text(s.get(f)) for f in TEXT_FIELDS), key + ": missing text field")
        for field in LIST_FIELDS:
            check(isinstance(s.get(field), list) and s[field] and all(map(text, s[field])), key + ": " + field)
        check(s["answer_atoms"] == [a["task"] for a in packs[key]["direct_tasks"]], key + ": tasks changed")
        for field, opts in FEATURES.items():
            check(s.get(field) in opts.split(), key + ": " + field)
        issues = []
        walk({k:s[k] for k in EXTRA}, key, issues)
        check(not issues and not recursively_find_forbidden(s), key + ": contamination")
        check(not s.get("permitted_fact_blocks") and not s.get("permitted_derived_designs"),
              key + ": put sourced facts and inferences in materials")
        check(s["question_scope"] != "generic_capability" or
              (s["project_reference_policy"] == "forbidden" and not s.get("permitted_fact_blocks")),
              key + ": unexpected project facts")
    index(covered, "question_id", questions)
    path = out/"specs.json"
    save(path, data)
    legacy(out, "validate_answer_spec_purity_v002", "purity.json", "--interviewer-only", proj,
           "--dialogue-context-cards", ctx/"cards.json", "--dialogue-context-validation",
           ctx/"context_check.json", "--answer-specs", path)
    legacy(out, "validate_response_artifact_contract", "contract.json",
           "--answer-specs", path, "--require-answer-space")
    legacy(out, "validate_open_reasoning_graph", "graph.json", "--answer-specs", path)
    return len(questions)


def materials(out, data, run):
    """Anchor facts to the frozen case. Keep raw sources and reviewer notes out of projection."""
    qs = index(load(run/"split/qa.json")["qa_items"], "question_id")
    rows = index(data["items"], "question_id", qs)
    ev = index(load(run/"split/evidence.json"), "transcript_evidence_id")
    specs = {s["question_ids"][0]:s for s in load(run/"specs/specs.json")["answer_specs"]}
    facts = {}
    case = data.get("case_id")
    if case:
        check(case.isidentifier(), "invalid case id")
        base = Path.cwd()/"cases"/case
        path = base/"05_analysis_input.json"
        check(sha(path) == data["frozen_sha256"], "frozen input changed")
        src = load(path)
        check(src["case"]["case_id"] == case, "wrong case")
        original = index(load(base/"transcript_evidence.json"), "transcript_evidence_id")
        check(all(original[k] == v for k,v in ev.items()), "transcript mismatch")
        facts = {g["project_id"]:g["course_standard_logic"] for g in src["project_groups"]}
    roles = load(run/"split/qa.json")["interviewer_speakers"]
    for key, row in rows.items():
        check(isinstance(row["materials"], list) and (row["materials"] or text(row.get("reason"))),
              key + ": missing material decision")
        for m in row["materials"]:
            kind = m["source_type"]
            check(text(m["claim"]) and text(m["boundary"]) and type(m["usable_in_answer"]) is bool,
                  key + ": invalid claim")
            if kind == "verified_course_fact":
                project = qs[key].get("provisional_project_id") or qs[key].get("project_id")
                check(project and project == m["project_id"] and project in facts, key + ": wrong project")
                node = facts[project]
                check(m["source_ids"], key + ": missing fact path")
                for name in m["source_ids"]:
                    node = node[name]
                check(node == m["claim"], key + ": unbound course fact")
            elif kind == "candidate_stated_constraint":
                check(m["source_ids"] and set(m["source_ids"]) <= ev.keys() and
                      all(ev[t]["speaker"] not in roles
                          for t in m["source_ids"]), key + ": invalid constraint")
                check(all(m["claim"] not in ev[t]["text"] for t in m["source_ids"]), key + ": raw quote")
            elif kind == "reasoned_inference":
                check(text(m["confirm"]), key + ": missing confirmation")
            else:
                check(kind == "personal_fact_missing" and not m["usable_in_answer"], key + ": unknown fact")
            if m["usable_in_answer"]:
                check(specs[key]["question_scope"] != "generic_capability" and
                      (kind != "verified_course_fact" or specs[key]["project_reference_policy"] != "forbidden"),
                      key + ": unauthorized context")
    save(out/"ledger.json", data)
    return len(rows)


def diagnosis(out, data, run):
    source = run/"specs"
    ss = index(load(source/"specs.json")["answer_specs"], "answer_spec_id")
    qs = index(load(run/"split/qa.json")["qa_items"], "question_id")
    decisions = index(data["dispositions"], "question_id", qs)
    findings = index(data["findings"], "finding_id") if data["findings"] != [] else {}
    used = []
    for key, row in decisions.items():
        check(text(row["reason"]) and row["evidence_ids"] and set(row["evidence_ids"]) <=
              set(qs[key]["answer_evidence_ids"]), key + ": unsupported judgment")
        check(row["status"] in ("selected", "not_selected", "review"), key + ": disposition")
        check(row["status"] != "review", key + ": unresolved; teacher review required")
        if row["status"] != "selected":
            check(not row.get("finding_id"), key + ": inconsistent disposition")
        else:
            fid = row["finding_id"]
            used.append(dict(finding_id=fid))
            f = findings[fid]
            check(text(f["diagnosis"]) and f["question_ids"] == [key] ==
                  ss[f["answer_spec_id"]]["question_ids"], key + ": broken link")
    index(used, "finding_id", findings)
    save(out/"diagnosis.json", data)
    result = legacy(out, "prepare_reference_answer_input_v003", "projection.json",
                    "--answer-specs", source/"specs.json", "--analysis-result", out/"diagnosis.json",
                    "--answer-spec-purity", source/"purity.json", "--answer-spec-contract", source/"contract.json",
                    "--open-reasoning-graph", source/"graph.json", "--dialogue-context-validation",
                    run/"context/context_check.json")
    ledger = index(load(run/"materials/ledger.json")["items"], "question_id", qs)
    for item in result["answers"]:
        target = item["answer_spec"]
        original = ss[item["answer_spec_id"]]
        target.update({key: original[key] for key in EXTRA})
        target["permitted_fact_blocks"] = [
            {k:m[k] for k in ("source_type","claim","boundary")}
            for m in ledger[original["question_ids"][0]]["materials"]
            if m["usable_in_answer"] and m["source_type"] != "reasoned_inference"]
        target["permitted_derived_designs"] = [
            {k:m[k] for k in ("source_type","claim","boundary")}
            for m in ledger[original["question_ids"][0]]["materials"]
            if m["usable_in_answer"] and m["source_type"] == "reasoned_inference"]
        check(set(target) <= SAFE_SPEC_KEYS | EXTRA and set(target["dialogue_context"]) == CONTEXT_SAFE_KEYS,
              "projection outside allowed fields")
    save(out/"reference_input.json", result)
    legacy(out, "validate_reference_answer_input", "", "--input", out/"reference_input.json",
           "--require-answer-space")
    return len(decisions)


def answers(out, data, run):
    src = run/"diagnosis/reference_input.json"
    inputs = {i["finding_id"]:i for i in load(src)["answers"]}
    rows = index(data["answers"], "finding_id", inputs)
    for fid, row in rows.items():
        check(row["answer_spec_id"] == inputs[fid]["answer_spec_id"] and text(row["reference_answer"]),
              fid + ": answer link")
    save(out/"answers.json", data)
    args = ("--input", src, "--answers", out/"answers.json")
    legacy(out, "validate_reference_answer_input", "", *args, "--require-answer-space")
    if rows:
        legacy(out, "validate_reference_answer_independence", "independence.json", *args)
        legacy(out, "detect_candidate_answer_echo", "echo.json", "--qa-items", run/"split/qa.json",
               "--transcript-evidence", run/"split/evidence.json", "--reference-input", src,
               "--answers", out/"answers.json")
    return len(rows)


def review(out, data, run):
    rows = {r["finding_id"]: r for r in load(run/"answers/answers.json")["answers"]}
    checks = index(data["finding_checks"], "finding_id", rows)
    check(data["overall_status"] == "pass" and data["mode"] == "single_agent_self_review"
          and text(data["coverage_review"]), "incomplete semantic review")
    for fid, row in checks.items():
        check(row["status"] == "pass" and text(row["reason"]) and all(row[k] is True for k in
              ("scope", "direct_answer", "fact_boundary", "independence", "student_language")),
              fid + ": rewrite required")
    save(out/"review.json", data)
    save(out/"approved_answers.json", {fid:x["reference_answer"] for fid,x in rows.items()})
    return len(checks)


def runtime():
    registry = ROOT/"config/prompt_registry.json"
    doc = load(registry)
    check(doc["active_release"]["release_id"] == "v027_execution_integrity_v002", "inactive release")
    manifest = load(HERE/"manifest.json")
    release = doc["active_release"]
    check(release["release_id"] == manifest["release_id"] and
          ROOT/release["entrypoint"] == HERE/"pipeline.py" and
          ROOT/release["workflow_path"] == HERE/"SKILL.md", "wrong release entrypoint")
    for key, name in manifest["overrides"].items():
        check(ROOT/doc["active_versions"][key]["path"] == HERE/name, "wrong prompt: " + key)
    files = [ROOT/"SKILL.md", registry, ROOT/"config/analysis_corrections.json", HERE/"manifest.json", Path(__file__),
             *HERE.glob("*.md"), *SCRIPTS.glob("*.py"),
             *(ROOT/x["path"] for x in doc["active_versions"].values())]
    return {str(p.relative_to(ROOT)):sha(p) for p in files}


def verify(run):
    previous = "start"
    versions = runtime()
    for i, stage in enumerate(STAGES):
        path = run/stage
        if not path.exists():
            check(not any((run/s).exists() for s in STAGES[i+1:]), "stage gap")
            return stage, previous
        receipt = load(path/"receipt.json")
        check(receipt["previous"] == previous and receipt["stage"] == stage and
              receipt["versions"] == versions and receipt["files"] == hashes(path), stage + ": changed")
        previous = sha(path/"receipt.json")
    return "checked", previous


def hashes(path):
    return {p.name:sha(p) for p in path.iterdir() if p.name != "receipt.json"}


def submit(run, stage, data, previous):
    check(stage in STAGES and verify(run) == (stage, previous), "wrong stage or stale receipt")
    run.mkdir(exist_ok=True, parents=True)
    versions = runtime()
    with TemporaryDirectory(dir=run) as tmp:
        out = Path(tmp)
        count = globals()[stage](out, data, run)
        check(versions == runtime() and verify(run) == (stage, previous), "inputs changed during stage")
        save(out/"receipt.json", dict(stage=stage, count=count, previous=previous, files=hashes(out),
             nonce=uuid4().hex, versions=versions, time=datetime.now(timezone.utc).isoformat()))
        # Publish only complete, checked outputs; a failed attempt cannot advance the run.
        out.rename(run/stage)
    return verify(run)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id")
    parser.add_argument("stage", choices=(*STAGES,"status"))
    parser.add_argument("submission", type=Path, nargs="?")
    args = parser.parse_args()
    check(args.run_id.isidentifier(), "invalid run_id")
    folder = Path.cwd()/"cases"/"v027_execution_integrity_v002"/args.run_id
    if args.stage == "status":
        state = verify(folder)
    else:
        payload = load(args.submission)
        state = submit(folder, args.stage, payload["data"], payload["previous"])
    print(json.dumps(dict(next_stage=state[0], previous=state[1])))
