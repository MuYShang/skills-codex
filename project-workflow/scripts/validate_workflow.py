#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


TERMINAL_OR_WAITING = {
    "succeeded",
    "blocked",
    "needs_fix",
    "needs_review",
    "needs_user_confirmation",
    "skipped",
    "pending",
    "queued",
}

SUMMARY_BUCKETS = [
    "succeeded",
    "in_progress",
    "pending",
    "queued",
    "blocked",
    "needs_fix",
    "needs_review",
    "needs_user_confirmation",
    "skipped",
]

EVIDENCE_KINDS = {"command", "test", "review", "manual", "artifact", "risk", "rollback", "note", "status_update"}
EVIDENCE_RESULTS = {"passed", "failed", "not_run", "partial", "unknown", "succeeded", "needs_fix", "needs_review", "needs_user_confirmation", "blocked", "skipped", "pending", "queued", "in_progress"}


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return None
    except json.JSONDecodeError as exc:
        return {"__invalid_json__": f"{exc.msg} at line {exc.lineno}, column {exc.colno}"}


def rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def add(items: list[dict[str, Any]], severity: str, code: str, message: str, file: Path | None = None) -> None:
    item: dict[str, Any] = {"severity": severity, "code": code, "message": message}
    if file is not None:
        item["file"] = str(file)
    items.append(item)


def validate_markdown_locations(workflow: Path, issues: list[dict[str, Any]]) -> None:
    for path in workflow.rglob("*.md"):
        relative = path.relative_to(workflow).as_posix()
        allowed = (
            relative.startswith("plans/")
            and relative.endswith("/plan.md")
        ) or (
            relative.startswith("decisions/")
        )
        if not allowed:
            add(issues, "error", "markdown_not_allowed", "Markdown is only allowed under plans/**/plan.md or decisions/**/*.md", path)


def validate_project_local(root: Path, workflow: Path, issues: list[dict[str, Any]]) -> None:
    try:
        workflow.resolve().relative_to(root.resolve())
    except ValueError:
        add(issues, "error", "workflow_outside_project", ".ai-workflow must be inside the project root", workflow)
    config = read_json(workflow / "config.json")
    if not config:
        add(issues, "error", "missing_config", "Missing .ai-workflow/config.json", workflow / "config.json")
        return
    if isinstance(config, dict) and "__invalid_json__" in config:
        add(issues, "error", "invalid_config_json", config["__invalid_json__"], workflow / "config.json")
        return
    project_root = config.get("project_root")
    workflow_root = config.get("workflow_root")
    if project_root and Path(project_root).resolve() != root.resolve():
        add(issues, "warning", "project_root_mismatch", "config.json project_root differs from the requested root", workflow / "config.json")
    if workflow_root and Path(workflow_root).resolve() != workflow.resolve():
        add(issues, "warning", "workflow_root_mismatch", "config.json workflow_root differs from this project's .ai-workflow", workflow / "config.json")
    rules = config.get("rules", {})
    if rules.get("project_local_only") is not True:
        add(issues, "warning", "project_local_only_missing", "config.json should set rules.project_local_only=true", workflow / "config.json")
    if rules.get("prefer_status_update_script") is not True:
        add(issues, "warning", "status_update_script_rule_missing", "config.json should set rules.prefer_status_update_script=true", workflow / "config.json")
    if rules.get("prefer_evidence_script") is not True:
        add(issues, "warning", "evidence_script_rule_missing", "config.json should set rules.prefer_evidence_script=true", workflow / "config.json")
    if rules.get("prefer_close_change_script") is not True:
        add(issues, "warning", "close_change_script_rule_missing", "config.json should set rules.prefer_close_change_script=true", workflow / "config.json")
    if rules.get("prefer_refresh_context_script") is not True:
        add(issues, "warning", "refresh_context_script_rule_missing", "config.json should set rules.prefer_refresh_context_script=true", workflow / "config.json")
    if rules.get("require_parallel_groups_in_task_board") is not True:
        add(issues, "warning", "parallel_groups_rule_missing", "config.json should set rules.require_parallel_groups_in_task_board=true", workflow / "config.json")
    if rules.get("allow_direct_lane_without_artifacts") is not True:
        add(issues, "warning", "direct_lane_rule_missing", "config.json should set rules.allow_direct_lane_without_artifacts=true", workflow / "config.json")
    if rules.get("allow_lite_lane_minimal_artifacts") is not True:
        add(issues, "warning", "lite_lane_rule_missing", "config.json should set rules.allow_lite_lane_minimal_artifacts=true", workflow / "config.json")
    if rules.get("require_prd_for_full_lane") is not True:
        add(issues, "warning", "full_lane_prd_rule_missing", "config.json should set rules.require_prd_for_full_lane=true", workflow / "config.json")
    if rules.get("require_plan_before_apply_for_full_lane") is not True:
        add(issues, "warning", "full_lane_plan_rule_missing", "config.json should set rules.require_plan_before_apply_for_full_lane=true", workflow / "config.json")


def validate_changes_index(workflow: Path, issues: list[dict[str, Any]]) -> None:
    index_file = workflow / "changes" / "index.json"
    index = read_json(index_file)
    if index is None:
        add(issues, "warning", "missing_changes_index", "Missing .ai-workflow/changes/index.json", index_file)
        return
    if isinstance(index, dict) and "__invalid_json__" in index:
        add(issues, "error", "invalid_changes_index_json", index["__invalid_json__"], index_file)
        return
    if not isinstance(index, dict):
        add(issues, "error", "invalid_changes_index", "changes/index.json must be a JSON object", index_file)
        return
    changes = index.get("changes", [])
    if not isinstance(changes, list):
        add(issues, "error", "invalid_changes_list", "changes/index.json changes must be a list", index_file)
        return
    seen: set[str] = set()
    for item in changes:
        change_id = item.get("change_id") if isinstance(item, dict) else None
        if not change_id:
            add(issues, "warning", "change_missing_id", "Change index item is missing change_id", index_file)
            continue
        if change_id in seen:
            add(issues, "error", "duplicate_index_change_id", f"Duplicate change id {change_id} in changes/index.json", index_file)
        seen.add(change_id)
    active = index.get("active_change_id")
    if active and active not in seen:
        add(issues, "warning", "active_change_missing_from_index", f"active_change_id {active} is not listed in changes", index_file)


def load_task_ids(tasks_file: Path, issues: list[dict[str, Any]]) -> set[str]:
    tasks = read_json(tasks_file)
    if tasks is None:
        return set()
    if isinstance(tasks, dict) and "__invalid_json__" in tasks:
        add(issues, "error", "invalid_tasks_json", tasks["__invalid_json__"], tasks_file)
        return set()
    ids: set[str] = set()
    for task in tasks.get("tasks", []):
        task_id = task.get("id")
        if task_id in ids:
            add(issues, "error", "duplicate_task_id", f"Duplicate task id {task_id}", tasks_file)
        if task_id:
            ids.add(task_id)
        if "risk" not in task:
            add(issues, "warning", "missing_task_risk", f"Task {task_id or '<unknown>'} should include risk", tasks_file)
    return ids


def active_stage(workflow: Path, change_id: str) -> str | None:
    current = read_json(workflow / "state" / "current.json")
    if isinstance(current, dict) and current.get("active_change_id") == change_id:
        return current.get("stage")
    return None


def index_item(workflow: Path, change_id: str) -> dict[str, Any]:
    index = read_json(workflow / "changes" / "index.json")
    if isinstance(index, dict):
        for item in index.get("changes", []):
            if isinstance(item, dict) and item.get("change_id") == change_id:
                return item
    return {}


def artifact_mode(path: Path) -> str | None:
    data = read_json(path)
    if isinstance(data, dict) and "__invalid_json__" not in data:
        mode = data.get("flow_mode") if path.name == "task-board.json" else data.get("mode")
        if mode in {"lite", "full"}:
            return mode
    return None


def change_mode(workflow: Path, change_id: str) -> str | None:
    item = index_item(workflow, change_id)
    candidates = [
        item.get("mode"),
        artifact_mode(workflow / "tasks" / change_id / "tasks.json"),
        artifact_mode(workflow / "execution" / change_id / "task-board.json"),
        artifact_mode(workflow / "requirements" / change_id / "clarification.json"),
        artifact_mode(workflow / "prds" / change_id / "prd.json"),
        artifact_mode(workflow / "proposals" / change_id / "proposal.json"),
    ]
    for mode in candidates:
        if mode in {"lite", "full"}:
            return mode
    return None


def validate_full_lane_artifacts(workflow: Path, change_id: str, issues: list[dict[str, Any]]) -> None:
    if change_mode(workflow, change_id) != "full":
        return
    stage = active_stage(workflow, change_id)
    strict_stages = {"applying", "verifying", "reviewing", "rollback-ready", "complete", "archived"}

    prd_file = workflow / "prds" / change_id / "prd.json"
    prd = read_json(prd_file)
    if prd is None:
        add(issues, "error", "missing_full_lane_prd", "Full lane changes require prds/<change-id>/prd.json", prd_file)
    elif isinstance(prd, dict) and "__invalid_json__" in prd:
        add(issues, "error", "invalid_prd_json", prd["__invalid_json__"], prd_file)
    elif not isinstance(prd, dict):
        add(issues, "error", "invalid_prd", "prd.json must be a JSON object", prd_file)
    else:
        if prd.get("change_id") != change_id:
            add(issues, "error", "prd_change_mismatch", f"prd.json change_id should be {change_id}", prd_file)
        if prd.get("mode") != "full":
            add(issues, "warning", "prd_mode_mismatch", "Full lane prd.json should set mode=full", prd_file)
        if prd.get("required") is not True:
            add(issues, "warning", "prd_not_marked_required", "Full lane prd.json should set required=true", prd_file)

    plan_file = workflow / "plans" / change_id / "plan.md"
    if not plan_file.exists():
        severity = "error" if stage in strict_stages else "warning"
        add(issues, severity, "missing_full_lane_plan", "Full lane changes should have plans/<change-id>/plan.md before apply", plan_file)


def validate_board(root: Path, workflow: Path, change_id: str, issues: list[dict[str, Any]]) -> None:
    tasks_file = workflow / "tasks" / change_id / "tasks.json"
    board_file = workflow / "execution" / change_id / "task-board.json"
    handoffs_file = workflow / "execution" / change_id / "handoffs.json"
    task_ids = load_task_ids(tasks_file, issues)

    if not board_file.exists():
        if task_ids:
            stage = active_stage(workflow, change_id)
            severity = "error" if stage in {"applying", "verifying", "reviewing", "rollback-ready", "complete", "archived"} else "warning"
            add(issues, severity, "missing_task_board", "Code execution requires execution/<change-id>/task-board.json before apply/resume", board_file)
        return

    board = read_json(board_file)
    if isinstance(board, dict) and "__invalid_json__" in board:
        add(issues, "error", "invalid_task_board_json", board["__invalid_json__"], board_file)
        return
    if not isinstance(board, dict):
        add(issues, "error", "invalid_task_board", "task-board.json must be a JSON object", board_file)
        return

    tasks_data = read_json(tasks_file)
    if isinstance(tasks_data, dict) and "__invalid_json__" not in tasks_data:
        task_mode = tasks_data.get("mode")
        board_flow_mode = board.get("flow_mode")
        if task_mode in {"lite", "full"} and board_flow_mode not in {"lite", "full"}:
            add(issues, "warning", "missing_board_flow_mode", "task-board.json should include flow_mode=lite|full from tasks.json", board_file)
        elif task_mode in {"lite", "full"} and board_flow_mode in {"lite", "full"} and task_mode != board_flow_mode:
            add(issues, "warning", "board_flow_mode_mismatch", f"task-board.json flow_mode={board_flow_mode} differs from tasks.json mode={task_mode}", board_file)
    if board.get("mode") in {"lite", "full"}:
        add(issues, "error", "board_mode_confused_with_flow_mode", "task-board.json mode must be parallel|sequential; use flow_mode for lite|full", board_file)
    elif board.get("mode") not in {"parallel", "sequential", None}:
        add(issues, "warning", "unknown_board_execution_mode", "task-board.json mode should be parallel or sequential", board_file)

    board_tasks = board.get("tasks", [])
    parallel_plan = board.get("parallel_plan")
    if not isinstance(parallel_plan, list):
        add(issues, "warning", "missing_parallel_plan", "task-board.json should include parallel_plan", board_file)
    board_ids = {task.get("id") for task in board_tasks if task.get("id")}
    for task_id in task_ids - board_ids:
        add(issues, "warning", "task_missing_from_board", f"Task {task_id} exists in tasks.json but not task-board.json", board_file)
    for task_id in board_ids - task_ids:
        add(issues, "warning", "board_task_missing_from_tasks", f"Task {task_id} exists in task-board.json but not tasks.json", board_file)

    group_order = {}
    if isinstance(parallel_plan, list):
        for index, item in enumerate(parallel_plan):
            if isinstance(item, dict) and item.get("group"):
                group_order[item["group"]] = index

    active_claims: dict[str, str] = {}
    needs_confirmation: list[str] = []
    group_files: dict[str, dict[str, str]] = {}
    task_groups = {task.get("id"): task.get("parallel_group") for task in board_tasks if task.get("id")}
    for task in board_tasks:
        task_id = task.get("id", "<unknown>")
        status = task.get("status")
        group_id = task.get("parallel_group")
        if not group_id:
            add(issues, "warning", "missing_parallel_group", f"Task {task_id} should include parallel_group", board_file)
        if group_id and task.get("risk") in {"high", "critical"}:
            same_group = [other.get("id") for other in board_tasks if other.get("parallel_group") == group_id and other.get("id") != task_id]
            if same_group:
                add(issues, "error", "high_risk_parallel_group", f"Task {task_id} is high/critical risk but shares parallel_group {group_id} with {', '.join(same_group)}", board_file)
        if group_id:
            files_for_group = group_files.setdefault(group_id, {})
            for task_file in (task.get("planned_files", []) or task.get("files_claimed", []) or []):
                owner = files_for_group.get(task_file)
                if owner:
                    add(issues, "error", "parallel_group_file_conflict", f"File {task_file} appears in parallel group {group_id} for both {owner} and {task_id}", board_file)
                files_for_group[task_file] = task_id
            for dependency in task.get("depends_on", []) or []:
                dependency_group = task_groups.get(dependency)
                if dependency_group == group_id:
                    add(issues, "error", "dependency_in_same_parallel_group", f"Task {task_id} depends on {dependency} but both are in {group_id}", board_file)
                if dependency_group and group_id and group_order.get(dependency_group, -1) > group_order.get(group_id, -1):
                    add(issues, "error", "dependency_after_task_group", f"Task {task_id} is scheduled before dependency {dependency}", board_file)
        if status == "in_progress":
            add(issues, "error", "in_progress_task", f"Task {task_id} is still in_progress; turn-end state must be explicit", board_file)
        if status == "needs_user_confirmation":
            needs_confirmation.append(task_id)
        if status == "in_progress":
            if not task.get("assigned_agent"):
                add(issues, "error", "missing_assigned_agent", f"Task {task_id} is claimed but has no assigned_agent", board_file)
            if not task.get("claim_token"):
                add(issues, "error", "missing_claim_token", f"Task {task_id} is claimed but has no claim_token", board_file)
        if status in {"in_progress", "queued"}:
            for claimed in task.get("files_claimed", []):
                owner = active_claims.get(claimed)
                if owner:
                    add(issues, "error", "file_claim_conflict", f"File {claimed} is claimed by both {owner} and {task_id}", board_file)
                active_claims[claimed] = task_id
        if status not in TERMINAL_OR_WAITING and status != "in_progress":
            add(issues, "warning", "unknown_task_status", f"Task {task_id} has unknown status {status}", board_file)

    if needs_confirmation:
        handoffs = read_json(handoffs_file)
        if not isinstance(handoffs, dict):
            add(issues, "error", "missing_handoffs", "Tasks need user confirmation but handoffs.json is missing or invalid", handoffs_file)
        else:
            open_task_ids = {
                item.get("task_id")
                for item in handoffs.get("items", [])
                if item.get("status") == "open" and item.get("type") == "user_confirmation"
            }
            for task_id in needs_confirmation:
                if task_id not in open_task_ids:
                    add(issues, "error", "missing_confirmation_handoff", f"Task {task_id} needs user confirmation but has no open handoff item", handoffs_file)

    summary = board.get("summary", {})
    if isinstance(summary, dict):
        for key, listed in summary.items():
            if not isinstance(listed, list):
                add(issues, "warning", "invalid_summary_bucket", f"summary.{key} should be a list", board_file)
        expected = {bucket: [] for bucket in SUMMARY_BUCKETS}
        for task in board_tasks:
            task_id = task.get("id")
            status = task.get("status")
            if task_id and status in expected:
                expected[status].append(task_id)
        for bucket, expected_ids in expected.items():
            if sorted(summary.get(bucket, [])) != sorted(expected_ids):
                add(issues, "warning", "stale_task_board_summary", f"summary.{bucket} does not match task statuses", board_file)


def validate_grilling(workflow: Path, change_id: str, issues: list[dict[str, Any]]) -> None:
    clarification_file = workflow / "requirements" / change_id / "clarification.json"
    grilling_file = workflow / "requirements" / change_id / "grilling.jsonl"
    clarification = read_json(clarification_file)
    if clarification is None:
        return
    if isinstance(clarification, dict) and "__invalid_json__" in clarification:
        add(issues, "error", "invalid_clarification_json", clarification["__invalid_json__"], clarification_file)
        return
    if not isinstance(clarification, dict):
        add(issues, "error", "invalid_clarification", "clarification.json must be a JSON object", clarification_file)
        return
    if clarification.get("grilling_used") is not True:
        return
    if not grilling_file.exists():
        add(issues, "error", "missing_grilling_log", "clarification.json has grilling_used=true but grilling.jsonl is missing", grilling_file)
        return
    for lineno, line in enumerate(grilling_file.read_text(encoding="utf-8-sig").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            add(issues, "error", "invalid_grilling_jsonl", f"Invalid JSONL at line {lineno}: {exc.msg}", grilling_file)
            continue
        if not item.get("question") and item.get("source") != "codebase":
            add(issues, "warning", "grilling_missing_question", f"Line {lineno} should include question unless source=codebase", grilling_file)
        if "recommended_answer" not in item:
            add(issues, "warning", "grilling_missing_recommended_answer", f"Line {lineno} should include recommended_answer", grilling_file)
        if "resolved" not in item:
            add(issues, "warning", "grilling_missing_resolved", f"Line {lineno} should include resolved", grilling_file)


def discover_change_ids(workflow: Path) -> list[str]:
    ids: set[str] = set()
    for folder in ["prds", "tasks", "execution", "proposals", "requirements", "spec-deltas", "design", "plans", "review", "verification", "rollback"]:
        base = workflow / folder
        if base.exists():
            ids.update(path.name for path in base.iterdir() if path.is_dir())
    index = read_json(workflow / "changes" / "index.json")
    if isinstance(index, dict):
        ids.update(item.get("change_id") for item in index.get("changes", []) if isinstance(item, dict) and item.get("change_id"))
    evidence = workflow / "evidence"
    if evidence.exists():
        ids.update(path.stem for path in evidence.glob("*.jsonl"))
    return sorted(ids)


def validate_evidence(workflow: Path, change_id: str, issues: list[dict[str, Any]]) -> None:
    evidence_file = workflow / "evidence" / f"{change_id}.jsonl"
    if not evidence_file.exists():
        return
    seen: set[str] = set()
    for lineno, line in enumerate(evidence_file.read_text(encoding="utf-8-sig").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            add(issues, "error", "invalid_evidence_jsonl", f"Invalid JSONL at line {lineno}: {exc.msg}", evidence_file)
            continue
        evidence_id = item.get("evidence_id")
        if not evidence_id:
            add(issues, "warning", "evidence_missing_id", f"Evidence line {lineno} is missing evidence_id", evidence_file)
        elif evidence_id in seen:
            add(issues, "error", "duplicate_evidence_id", f"Duplicate evidence_id {evidence_id}", evidence_file)
        elif evidence_id:
            seen.add(evidence_id)
        if item.get("change_id") and item.get("change_id") != change_id:
            add(issues, "error", "evidence_change_mismatch", f"Evidence line {lineno} has change_id {item.get('change_id')} but file belongs to {change_id}", evidence_file)
        if item.get("kind") and item.get("kind") not in EVIDENCE_KINDS:
            add(issues, "warning", "unknown_evidence_kind", f"Evidence line {lineno} has unknown kind {item.get('kind')}", evidence_file)
        if item.get("result") and item.get("result") not in EVIDENCE_RESULTS:
            add(issues, "warning", "unknown_evidence_result", f"Evidence line {lineno} has unknown result {item.get('result')}", evidence_file)


def validate_completion(workflow: Path, change_id: str, issues: list[dict[str, Any]]) -> None:
    current = read_json(workflow / "state" / "current.json")
    active = isinstance(current, dict) and current.get("active_change_id") == change_id
    complete_stage = isinstance(current, dict) and current.get("stage") in {"complete", "archived"}
    index = read_json(workflow / "changes" / "index.json")
    indexed_status = None
    if isinstance(index, dict):
        for item in index.get("changes", []):
            if isinstance(item, dict) and item.get("change_id") == change_id:
                indexed_status = item.get("status")
                break
    indexed_complete = indexed_status in {"complete", "archived"}
    if not ((active and complete_stage) or indexed_complete):
        return
    for folder, filename, code in [
        ("verification", "verification.json", "missing_completion_verification"),
        ("rollback", "rollback.json", "missing_completion_rollback"),
        ("review", "review.json", "missing_completion_review"),
    ]:
        path = workflow / folder / change_id / filename
        if not path.exists():
            add(issues, "error", code, f"Completed change is missing {folder}/{change_id}/{filename}", path)
    if indexed_status == "archived":
        archive_files = list((workflow / "archive").glob(f"*{change_id}.json")) + list((workflow / "archive").glob(f"*/*{change_id}.json"))
        if not archive_files:
            add(issues, "error", "missing_archive_record", f"Archived change is missing archive/**/{change_id}.json", workflow / "archive")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".", help="Project root containing .ai-workflow")
    parser.add_argument("--change-id", help="Validate one change id")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    workflow = root / ".ai-workflow"
    issues: list[dict[str, Any]] = []

    if not workflow.exists():
        add(issues, "error", "missing_workflow", "Missing .ai-workflow directory", workflow)
    else:
        validate_project_local(root, workflow, issues)
        validate_changes_index(workflow, issues)
        validate_markdown_locations(workflow, issues)
        change_ids = [args.change_id] if args.change_id else discover_change_ids(workflow)
        for change_id in change_ids:
            validate_grilling(workflow, change_id, issues)
            validate_full_lane_artifacts(workflow, change_id, issues)
            validate_evidence(workflow, change_id, issues)
            validate_board(root, workflow, change_id, issues)
            validate_completion(workflow, change_id, issues)

    errors = [issue for issue in issues if issue["severity"] == "error"]
    warnings = [issue for issue in issues if issue["severity"] == "warning"]
    result = {
        "ok": not errors,
        "checked_at": now(),
        "root": str(root),
        "workflow": str(workflow),
        "error_count": len(errors),
        "warning_count": len(warnings),
        "issues": issues,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(1 if errors else 0)


if __name__ == "__main__":
    main()
