#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DIRECTORIES = [
    "changes",
    "context",
    "specs",
    "state",
    "prds",
    "proposals",
    "requirements",
    "spec-deltas",
    "design",
    "decisions",
    "plans",
    "tasks",
    "execution",
    "review",
    "verification",
    "rollback",
    "archive",
    "evidence",
]

RULES = {
    "use_grilling_for_ambiguous_requirements": True,
    "use_grilling_for_high_risk_changes": True,
    "require_plan_before_apply": False,
    "require_plan_before_apply_for_full_lane": True,
    "require_task_board_before_code_changes": True,
    "require_verification_before_complete": True,
    "require_rollback_before_complete": True,
    "forbid_in_progress_tasks_at_turn_end": True,
    "project_local_only": True,
    "prefer_status_update_script": True,
    "prefer_evidence_script": True,
    "prefer_close_change_script": True,
    "prefer_refresh_context_script": True,
    "require_parallel_groups_in_task_board": True,
    "allow_direct_lane_without_artifacts": True,
    "allow_lite_lane_minimal_artifacts": True,
    "require_prd_for_full_lane": True,
    "check_skill_dependencies_on_init": True,
    "install_missing_bundled_skills_on_init": True,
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


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return default
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {path}: {exc.msg} at line {exc.lineno}, column {exc.colno}") from exc


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def append_jsonl(path: Path, event: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")


def rel(path: Path, workflow: Path) -> str:
    try:
        return ".ai-workflow/" + path.relative_to(workflow).as_posix()
    except ValueError:
        return str(path)


def ensure_workflow(root: Path) -> Path:
    root = root.resolve()
    workflow = root / ".ai-workflow"
    if not workflow.exists():
        raise SystemExit("Missing .ai-workflow. Run init_project_workflow.py first.")
    try:
        workflow.resolve().relative_to(root)
    except ValueError as exc:
        raise SystemExit("Refusing to migrate workflow files outside the project root.") from exc
    return workflow


def record(operations: list[dict[str, str]], action: str, path: Path, workflow: Path) -> None:
    operations.append({"action": action, "path": rel(path, workflow)})


def ensure_directories(workflow: Path, operations: list[dict[str, str]]) -> None:
    for directory in DIRECTORIES:
        path = workflow / directory
        if not path.exists():
            path.mkdir(parents=True, exist_ok=True)
            record(operations, "created_directory", path, workflow)


def ensure_config(root: Path, workflow: Path, operations: list[dict[str, str]]) -> None:
    path = workflow / "config.json"
    config = read_json(path, {})
    if not isinstance(config, dict):
        config = {}
    rules = config.get("rules") if isinstance(config.get("rules"), dict) else {}
    changed = False

    for key, value in RULES.items():
        if rules.get(key) != value:
            rules[key] = value
            changed = True

    desired = {
        "schema_version": 2,
        "workflow": "project-workflow",
        "project_root": str(root),
        "workflow_root": str(workflow),
        "markdown_allowed": ["plans/**/plan.md", "decisions/**/*.md"],
        "rules": rules,
    }
    for key, value in desired.items():
        if config.get(key) != value:
            config[key] = value
            changed = True

    if changed or not path.exists():
        write_json(path, config)
        record(operations, "updated", path, workflow)


def path_contract(change_id: str) -> dict[str, str]:
    return {
        "clarification": f".ai-workflow/requirements/{change_id}/clarification.json",
        "prd": f".ai-workflow/prds/{change_id}/prd.json",
        "proposal": f".ai-workflow/proposals/{change_id}/proposal.json",
        "design": f".ai-workflow/design/{change_id}/design.json",
        "plan": f".ai-workflow/plans/{change_id}/plan.md",
        "tasks": f".ai-workflow/tasks/{change_id}/tasks.json",
        "execution": f".ai-workflow/execution/{change_id}/task-board.json",
    }


def discover_change_ids(workflow: Path) -> list[str]:
    ids: set[str] = set()
    for folder in [
        "requirements",
        "prds",
        "proposals",
        "spec-deltas",
        "design",
        "decisions",
        "plans",
        "tasks",
        "execution",
        "review",
        "verification",
        "rollback",
    ]:
        base = workflow / folder
        if base.exists():
            ids.update(path.name for path in base.iterdir() if path.is_dir())
    return sorted(ids)


def ensure_index(workflow: Path, operations: list[dict[str, str]], warnings: list[str]) -> None:
    path = workflow / "changes" / "index.json"
    index = read_json(path, {"schema_version": 2, "updated_at": now(), "active_change_id": None, "changes": []})
    if not isinstance(index, dict):
        index = {"schema_version": 2, "updated_at": now(), "active_change_id": None, "changes": []}
    changes = index.get("changes") if isinstance(index.get("changes"), list) else []
    by_id = {item.get("change_id"): item for item in changes if isinstance(item, dict) and item.get("change_id")}
    changed = False

    for change_id in discover_change_ids(workflow):
        item = by_id.get(change_id)
        if item is None:
            item = {
                "change_id": change_id,
                "title": change_id,
                "mode": "full",
                "status": "draft",
                "created_at": now(),
                "updated_at": now(),
                "request": "",
                "paths": path_contract(change_id),
            }
            changes.append(item)
            by_id[change_id] = item
            changed = True
            warnings.append(f"Added missing change index entry for {change_id}.")
        elif item.get("paths") != path_contract(change_id):
            item["paths"] = path_contract(change_id)
            item["updated_at"] = now()
            changed = True

    current = read_json(workflow / "state" / "current.json", {})
    active_change = current.get("active_change_id") if isinstance(current, dict) else None
    if active_change and index.get("active_change_id") != active_change:
        index["active_change_id"] = active_change
        changed = True

    if index.get("schema_version") != 2:
        index["schema_version"] = 2
        changed = True
    if changed or not path.exists():
        index["updated_at"] = now()
        index["changes"] = changes
        write_json(path, index)
        record(operations, "updated", path, workflow)


def ensure_state(workflow: Path, operations: list[dict[str, str]]) -> None:
    path = workflow / "state" / "current.json"
    current = read_json(path, {})
    if not isinstance(current, dict):
        current = {}
    changed = not path.exists()
    if current.get("schema_version") != 2:
        current["schema_version"] = 2
        changed = True
    if "updated_at" not in current:
        current["updated_at"] = now()
        changed = True
    if "active_change_id" not in current:
        current["active_change_id"] = None
        changed = True
    if not current.get("stage"):
        current["stage"] = "initialized"
        changed = True
    if not current.get("next_action"):
        current["next_action"] = "Explore or propose the next user request."
        changed = True
    if not isinstance(current.get("blocked"), bool):
        current["blocked"] = False
        changed = True
    if not isinstance(current.get("blockers"), list):
        current["blockers"] = []
        changed = True
    if changed:
        current["updated_at"] = now()
        write_json(path, current)
        record(operations, "updated", path, workflow)
    progress = workflow / "state" / "progress.jsonl"
    if not progress.exists():
        progress.touch()
        record(operations, "created_file", progress, workflow)


def ensure_specs_index(workflow: Path, operations: list[dict[str, str]]) -> None:
    path = workflow / "specs" / "index.json"
    index = read_json(path, {"schema_version": 2, "updated_at": now(), "capabilities": []})
    if not isinstance(index, dict):
        index = {"schema_version": 2, "updated_at": now(), "capabilities": []}
    changed = False
    if index.get("schema_version") != 2:
        index["schema_version"] = 2
        changed = True
    if not isinstance(index.get("capabilities"), list):
        index["capabilities"] = []
        changed = True
    if changed or not path.exists():
        index["updated_at"] = now()
        write_json(path, index)
        record(operations, "updated", path, workflow)


def choose_mode(tasks: list[dict[str, Any]]) -> str:
    seen_files: set[str] = set()
    for task in tasks:
        if task.get("risk") in {"high", "critical"}:
            return "sequential"
        files = set(task.get("files", []))
        if seen_files.intersection(files):
            return "sequential"
        seen_files.update(files)
    return "parallel"


def create_task_board(workflow: Path, change_id: str, operations: list[dict[str, str]]) -> None:
    tasks_file = workflow / "tasks" / change_id / "tasks.json"
    board_file = workflow / "execution" / change_id / "task-board.json"
    if board_file.exists() or not tasks_file.exists():
        return
    tasks_data = read_json(tasks_file, {})
    tasks = tasks_data.get("tasks", []) if isinstance(tasks_data, dict) else []
    summary = {bucket: [] for bucket in SUMMARY_BUCKETS}
    board_tasks = []
    parallel_plan = []
    for index, task in enumerate(tasks, start=1):
        task_id = task.get("id")
        group_id = f"G{index}"
        if task_id:
            summary["pending"].append(task_id)
            parallel_plan.append({"group": group_id, "task_ids": [task_id], "reason": "migration-created sequential group"})
        board_tasks.append(
            {
                "id": task_id,
                "title": task.get("title", ""),
                "status": "pending",
                "risk": task.get("risk", "medium"),
                "depends_on": task.get("depends_on", []),
                "planned_files": task.get("files", []),
                "assigned_agent": None,
                "claim_token": None,
                "parallel_group": group_id if task_id else None,
                "files_claimed": [],
                "started_at": None,
                "completed_at": None,
                "attempts": 0,
                "result": {
                    "code_modified": False,
                    "files_changed": [],
                    "tests": [],
                    "review": {"result": "not_run", "findings": []},
                    "notes": [],
                },
                "next_action": None,
            }
        )
    write_json(
        board_file,
        {
            "schema_version": 2,
            "change_id": change_id,
            "updated_at": now(),
            "flow_mode": tasks_data.get("mode") or "full",
            "mode": choose_mode(tasks),
            "parallel_plan": parallel_plan,
            "warnings": [],
            "summary": summary,
            "tasks": board_tasks,
        },
    )
    record(operations, "created_file", board_file, workflow)


def ensure_change_runtime(workflow: Path, change_id: str, create_boards: bool, operations: list[dict[str, str]]) -> None:
    for base in ["requirements", "prds", "proposals", "spec-deltas", "design", "decisions", "plans", "tasks", "execution", "review", "verification", "rollback"]:
        path = workflow / base / change_id
        if not path.exists():
            path.mkdir(parents=True, exist_ok=True)
            record(operations, "created_directory", path, workflow)

    handoffs = workflow / "execution" / change_id / "handoffs.json"
    if not handoffs.exists():
        write_json(handoffs, {"schema_version": 2, "change_id": change_id, "updated_at": now(), "items": []})
        record(operations, "created_file", handoffs, workflow)
    agent_runs = workflow / "execution" / change_id / "agent-runs.jsonl"
    if not agent_runs.exists():
        agent_runs.touch()
        record(operations, "created_file", agent_runs, workflow)
    evidence = workflow / "evidence" / f"{change_id}.jsonl"
    if not evidence.exists():
        evidence.touch()
        record(operations, "created_file", evidence, workflow)
    if create_boards:
        create_task_board(workflow, change_id, operations)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".", help="Project root containing .ai-workflow")
    parser.add_argument("--create-missing-task-boards", action="store_true", help="Create task-board.json from tasks.json when missing")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    workflow = ensure_workflow(root)
    operations: list[dict[str, str]] = []
    warnings: list[str] = []

    ensure_directories(workflow, operations)
    ensure_config(root, workflow, operations)
    ensure_state(workflow, operations)
    ensure_specs_index(workflow, operations)
    ensure_index(workflow, operations, warnings)

    for change_id in discover_change_ids(workflow):
        ensure_change_runtime(workflow, change_id, args.create_missing_task_boards, operations)

    event = {
        "ts": now(),
        "change_id": None,
        "stage": "migration",
        "message": "Project workflow migrated or refreshed.",
        "files": [item["path"] for item in operations],
    }
    append_jsonl(workflow / "state" / "progress.jsonl", event)

    print(
        json.dumps(
            {
                "ok": True,
                "workflow": str(workflow),
                "updated_at": event["ts"],
                "operation_count": len(operations),
                "operations": operations,
                "warnings": warnings,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
