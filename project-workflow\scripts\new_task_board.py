#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SUMMARY_BUCKETS = ["succeeded", "in_progress", "pending", "queued", "blocked", "needs_fix", "needs_review", "needs_user_confirmation", "skipped"]


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def read_json(path: Path, default: Any) -> Any:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return default
    return data if isinstance(data, dict) else default


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def append_jsonl(path: Path, event: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")


def active_change_id(workflow: Path) -> str | None:
    current = read_json(workflow / "state" / "current.json", {})
    return current.get("active_change_id")


def normalize_files(task: dict[str, Any]) -> set[str]:
    return {str(item).replace("\\", "/") for item in task.get("files", []) if item}


def normalize_deps(task: dict[str, Any]) -> set[str]:
    return {str(item) for item in task.get("depends_on", []) if item}


def has_file_conflict(task: dict[str, Any], files_in_group: set[str]) -> bool:
    files = normalize_files(task)
    return bool(files and files.intersection(files_in_group))


def is_isolated_risk(task: dict[str, Any]) -> bool:
    return task.get("risk", "medium") in {"high", "critical"}


def assign_parallel_groups(tasks: list[dict[str, Any]], requested_mode: str) -> tuple[str, dict[str, str | None], list[dict[str, Any]], list[str]]:
    task_ids = [task.get("id") for task in tasks if task.get("id")]
    known_ids = set(task_ids)
    pending = list(task_ids)
    completed: set[str] = set()
    groups: dict[str, str | None] = {}
    plan: list[dict[str, Any]] = []
    warnings: list[str] = []
    task_by_id = {task.get("id"): task for task in tasks if task.get("id")}

    if requested_mode == "sequential":
        for index, task_id in enumerate(task_ids, start=1):
            group_id = f"G{index}"
            groups[task_id] = group_id
            plan.append({"group": group_id, "task_ids": [task_id], "reason": "sequential mode"})
        return "sequential", groups, plan, warnings

    group_index = 1
    while pending:
        eligible = []
        blocked_by_unknown: list[str] = []
        for task_id in pending:
            task = task_by_id[task_id]
            deps = normalize_deps(task)
            unknown = deps - known_ids
            if unknown:
                blocked_by_unknown.append(task_id)
                warnings.append(f"Task {task_id} depends on unknown task ids: {', '.join(sorted(unknown))}")
                continue
            if deps.issubset(completed):
                eligible.append(task_id)
        if not eligible:
            eligible = pending[:1]
            warnings.append("Dependency cycle or unresolved dependency detected; remaining tasks were split into sequential groups.")

        selected: list[str] = []
        files_in_group: set[str] = set()
        isolated_selected = False
        for task_id in eligible:
            task = task_by_id[task_id]
            if is_isolated_risk(task):
                if not selected:
                    selected.append(task_id)
                    isolated_selected = True
                continue
            if isolated_selected:
                continue
            if not has_file_conflict(task, files_in_group):
                selected.append(task_id)
                files_in_group.update(normalize_files(task))

        if not selected:
            selected = [eligible[0]]
        group_id = f"G{group_index}"
        group_index += 1
        for task_id in selected:
            groups[task_id] = group_id
            pending.remove(task_id)
            completed.add(task_id)

        reason = "isolated high/critical risk task" if len(selected) == 1 and is_isolated_risk(task_by_id[selected[0]]) else "parallel-safe batch"
        plan.append({"group": group_id, "task_ids": selected, "reason": reason})

    has_parallel_group = any(len(item["task_ids"]) > 1 for item in plan)
    mode = "parallel" if requested_mode == "parallel" or has_parallel_group else "sequential"
    return mode, groups, plan, warnings


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".", help="Project root containing .ai-workflow")
    parser.add_argument("--change-id", help="Change id; defaults to active change")
    parser.add_argument("--mode", choices=["auto", "parallel", "sequential"], default="auto")
    parser.add_argument("--force", action="store_true", help="Overwrite an existing task board")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    workflow = root / ".ai-workflow"
    if not workflow.exists():
        raise SystemExit("Missing .ai-workflow. Run init_project_workflow.py first.")
    try:
        workflow.resolve().relative_to(root)
    except ValueError as exc:
        raise SystemExit("Refusing to write task board outside the project root.") from exc

    change_id = args.change_id or active_change_id(workflow)
    if not change_id:
        raise SystemExit("No change id provided and no active change found.")

    tasks_file = workflow / "tasks" / change_id / "tasks.json"
    tasks_data = read_json(tasks_file, {})
    tasks = tasks_data.get("tasks", []) if isinstance(tasks_data.get("tasks", []), list) else []
    board_file = workflow / "execution" / change_id / "task-board.json"
    if board_file.exists() and not args.force:
        raise SystemExit(f"Task board already exists: {board_file}")

    generated_at = now()
    mode, group_assignments, parallel_plan, warnings = assign_parallel_groups(tasks, args.mode)
    summary = {bucket: [] for bucket in SUMMARY_BUCKETS}
    board_tasks = []
    for task in tasks:
        status = "pending"
        task_id = task.get("id")
        if task_id:
            summary["pending"].append(task_id)
        board_tasks.append(
            {
                "id": task_id,
                "title": task.get("title", ""),
                "status": status,
                "risk": task.get("risk", "medium"),
                "depends_on": task.get("depends_on", []),
                "planned_files": task.get("files", []),
                "assigned_agent": None,
                "claim_token": None,
                "parallel_group": group_assignments.get(task_id),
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

    board = {
        "schema_version": 2,
        "change_id": change_id,
        "updated_at": generated_at,
        "flow_mode": tasks_data.get("mode") or "full",
        "mode": mode,
        "parallel_plan": parallel_plan,
        "warnings": warnings,
        "summary": summary,
        "tasks": board_tasks,
    }
    write_json(board_file, board)
    handoffs = workflow / "execution" / change_id / "handoffs.json"
    if not handoffs.exists():
        write_json(handoffs, {"schema_version": 2, "change_id": change_id, "updated_at": generated_at, "items": []})
    (workflow / "execution" / change_id / "agent-runs.jsonl").touch(exist_ok=True)
    append_jsonl(workflow / "state" / "progress.jsonl", {"ts": generated_at, "change_id": change_id, "stage": "task-board-created", "message": f"Task board created in {mode} mode.", "files": [f".ai-workflow/execution/{change_id}/task-board.json"]})
    print(json.dumps({"change_id": change_id, "task_board": str(board_file), "mode": mode, "parallel_plan": parallel_plan, "warnings": warnings}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
