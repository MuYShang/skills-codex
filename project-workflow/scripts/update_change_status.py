#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


STAGES = {
    "initialized",
    "exploring",
    "grilling",
    "prd",
    "proposed",
    "specified",
    "designed",
    "planned",
    "applying",
    "verifying",
    "reviewing",
    "rollback-ready",
    "archived",
    "complete",
    "blocked",
}

BOARD_STATUSES = {
    "pending",
    "queued",
    "in_progress",
    "succeeded",
    "needs_fix",
    "needs_review",
    "needs_user_confirmation",
    "blocked",
    "skipped",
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

TASK_STATUS_MAP = {
    "pending": "pending",
    "queued": "pending",
    "in_progress": "in_progress",
    "succeeded": "done",
    "needs_fix": "blocked",
    "needs_review": "blocked",
    "needs_user_confirmation": "blocked",
    "blocked": "blocked",
    "skipped": "skipped",
}

DEFAULT_NEXT_ACTION = {
    "pending": "Task is waiting to be selected.",
    "queued": "Start implementation for this queued task.",
    "in_progress": "Finish implementation, tests, and self-review.",
    "succeeded": "No further task action required.",
    "needs_fix": "Fix failing tests or review findings, then retest.",
    "needs_review": "Review the task diff before marking it succeeded.",
    "needs_user_confirmation": "Ask the user for the required decision.",
    "blocked": "Resolve the blocker before continuing.",
    "skipped": "No further task action required unless scope changes.",
}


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


def parse_many(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        for item in value.split(","):
            item = item.strip()
            if item:
                result.append(item.replace("\\", "/"))
    return result


def parse_test(value: str) -> dict[str, Any]:
    value = value.strip()
    if value.startswith("{"):
        data = json.loads(value)
        if not isinstance(data, dict):
            raise SystemExit("--test JSON must be an object")
        return data
    parts = value.split("::", 2)
    if len(parts) < 2:
        raise SystemExit('--test must be JSON or "command::result::summary"')
    command, result = parts[0], parts[1]
    summary = parts[2] if len(parts) == 3 else ""
    return {"command": command, "result": result, "summary": summary}


def ensure_workflow(root: Path) -> Path:
    root = root.resolve()
    workflow = root / ".ai-workflow"
    if not workflow.exists():
        raise SystemExit("Missing .ai-workflow. Run init_project_workflow.py first.")
    try:
        workflow.resolve().relative_to(root)
    except ValueError as exc:
        raise SystemExit("Refusing to update workflow files outside the project root.") from exc
    return workflow


def active_change_id(workflow: Path) -> str | None:
    current = read_json(workflow / "state" / "current.json", {})
    return current.get("active_change_id") if isinstance(current, dict) else None


def merge_unique(existing: list[Any], new_items: list[Any]) -> list[Any]:
    result = list(existing)
    for item in new_items:
        if item not in result:
            result.append(item)
    return result


def rebuild_summary(board: dict[str, Any]) -> None:
    summary = {bucket: [] for bucket in SUMMARY_BUCKETS}
    for task in board.get("tasks", []):
        task_id = task.get("id")
        status = task.get("status")
        if task_id and status in summary:
            summary[status].append(task_id)
    board["summary"] = summary


def find_task(board: dict[str, Any], task_id: str) -> dict[str, Any]:
    for task in board.get("tasks", []):
        if task.get("id") == task_id:
            return task
    raise SystemExit(f"Task {task_id} was not found in task-board.json")


def ensure_result(task: dict[str, Any]) -> dict[str, Any]:
    result = task.get("result")
    if not isinstance(result, dict):
        result = {}
        task["result"] = result
    result.setdefault("code_modified", False)
    result.setdefault("files_changed", [])
    result.setdefault("tests", [])
    result.setdefault("review", {"result": "not_run", "findings": []})
    result.setdefault("notes", [])
    return result


def update_board_task(
    workflow: Path,
    change_id: str,
    task_id: str,
    status: str,
    agent_id: str | None,
    files_claimed: list[str],
    files_changed: list[str],
    tests: list[dict[str, Any]],
    review_result: str | None,
    review_findings: list[str],
    notes: list[str],
    next_action: str | None,
    code_modified: bool,
) -> dict[str, Any]:
    board_file = workflow / "execution" / change_id / "task-board.json"
    board = read_json(board_file, None)
    if not isinstance(board, dict):
        raise SystemExit("Missing execution/<change-id>/task-board.json. Run new_task_board.py first.")
    task = find_task(board, task_id)
    previous_status = task.get("status")
    timestamp = now()

    task["status"] = status
    task["updated_at"] = timestamp
    if agent_id:
        task["assigned_agent"] = agent_id
    if files_claimed:
        task["files_claimed"] = files_claimed

    if status == "in_progress":
        if not task.get("assigned_agent"):
            raise SystemExit("--agent-id is required when setting a task to in_progress")
        if previous_status != "in_progress":
            task["attempts"] = int(task.get("attempts") or 0) + 1
            task["started_at"] = timestamp
        task["completed_at"] = None
        task["claim_token"] = task.get("claim_token") or f"{task['assigned_agent']}:{task_id}:{timestamp}"
    elif status == "queued":
        if agent_id and not task.get("claim_token"):
            task["claim_token"] = f"{agent_id}:{task_id}:{timestamp}"
    elif status in {"succeeded", "needs_fix", "needs_review", "needs_user_confirmation", "blocked", "skipped"}:
        task["completed_at"] = timestamp

    result = ensure_result(task)
    if files_changed:
        result["files_changed"] = sorted(merge_unique(result.get("files_changed", []), files_changed))
    if tests:
        result["tests"] = result.get("tests", []) + tests
    if review_result:
        review = result.get("review") if isinstance(result.get("review"), dict) else {}
        review["result"] = review_result
        review["findings"] = merge_unique(review.get("findings", []), review_findings)
        result["review"] = review
    elif review_findings:
        review = result.get("review") if isinstance(result.get("review"), dict) else {"result": "not_run", "findings": []}
        review["findings"] = merge_unique(review.get("findings", []), review_findings)
        result["review"] = review
    if notes:
        result["notes"] = merge_unique(result.get("notes", []), notes)
    if code_modified or files_changed:
        result["code_modified"] = True

    task["next_action"] = next_action if next_action is not None else DEFAULT_NEXT_ACTION.get(status)
    board["updated_at"] = timestamp
    rebuild_summary(board)
    write_json(board_file, board)
    return {"previous_status": previous_status, "status": status, "task": task}


def sync_tasks_file(workflow: Path, change_id: str, board_task: dict[str, Any]) -> None:
    tasks_file = workflow / "tasks" / change_id / "tasks.json"
    data = read_json(tasks_file, {})
    if not isinstance(data, dict):
        return
    tasks = data.get("tasks")
    if not isinstance(tasks, list):
        return
    for task in tasks:
        if task.get("id") == board_task.get("id"):
            detailed = board_task.get("status")
            task["status"] = TASK_STATUS_MAP.get(detailed, task.get("status", "pending"))
            task["execution_status"] = detailed
            task["updated_at"] = now()
            break
    data["updated_at"] = now()
    write_json(tasks_file, data)


def update_current(workflow: Path, change_id: str, stage: str | None, next_action: str | None, no_activate: bool) -> None:
    if not stage and not next_action and no_activate:
        return
    path = workflow / "state" / "current.json"
    current = read_json(path, {})
    if not isinstance(current, dict):
        current = {}
    current.setdefault("schema_version", 2)
    current["updated_at"] = now()
    if not no_activate:
        current["active_change_id"] = change_id
    if stage:
        if stage not in STAGES:
            raise SystemExit(f"Unknown stage: {stage}")
        current["stage"] = stage
        current["blocked"] = stage == "blocked"
    if next_action is not None:
        current["next_action"] = next_action
    current.setdefault("blockers", [])
    write_json(path, current)


def update_index(workflow: Path, change_id: str, status: str | None, no_activate: bool) -> None:
    if not status and no_activate:
        return
    path = workflow / "changes" / "index.json"
    index = read_json(path, {"schema_version": 2, "changes": []})
    if not isinstance(index, dict):
        index = {"schema_version": 2, "changes": []}
    changes = index.get("changes") if isinstance(index.get("changes"), list) else []
    found = False
    for item in changes:
        if item.get("change_id") == change_id:
            if status:
                item["status"] = status
            item["updated_at"] = now()
            found = True
            break
    if not found:
        changes.append({"change_id": change_id, "title": change_id, "mode": "full", "status": status or "draft", "created_at": now(), "updated_at": now(), "request": "", "paths": {}})
    index["changes"] = changes
    index["schema_version"] = 2
    index["updated_at"] = now()
    if not no_activate:
        index["active_change_id"] = change_id
    write_json(path, index)


def upsert_confirmation_handoff(workflow: Path, change_id: str, task_id: str, question: str | None, context: str | None, next_step: str | None) -> None:
    path = workflow / "execution" / change_id / "handoffs.json"
    data = read_json(path, {"schema_version": 2, "change_id": change_id, "items": []})
    if not isinstance(data, dict):
        data = {"schema_version": 2, "change_id": change_id, "items": []}
    items = data.get("items") if isinstance(data.get("items"), list) else []
    existing = None
    for item in items:
        if item.get("task_id") == task_id and item.get("type") == "user_confirmation" and item.get("status") == "open":
            existing = item
            break
    if existing is None:
        existing = {"id": f"H{len(items) + 1}", "task_id": task_id, "type": "user_confirmation", "status": "open"}
        items.append(existing)
    existing["question_or_action"] = question or existing.get("question_or_action") or f"Confirm next action for task {task_id}."
    existing["context"] = context or existing.get("context") or "Task execution requires a user decision before continuing."
    existing["recommended_next_step"] = next_step or existing.get("recommended_next_step") or "Answer the confirmation question, then resume code execution."
    data["schema_version"] = 2
    data["change_id"] = change_id
    data["updated_at"] = now()
    data["items"] = items
    write_json(path, data)


def append_events(
    workflow: Path,
    change_id: str,
    stage: str | None,
    task_id: str | None,
    task_status: str | None,
    agent_id: str | None,
    files_changed: list[str],
    tests: list[dict[str, Any]],
    message: str | None,
) -> None:
    timestamp = now()
    progress_message = message or (
        f"Task {task_id} status updated to {task_status}." if task_id and task_status else f"Stage updated to {stage}."
    )
    append_jsonl(
        workflow / "state" / "progress.jsonl",
        {
            "ts": timestamp,
            "change_id": change_id,
            "stage": stage,
            "message": progress_message,
            "files": files_changed,
        },
    )
    if task_id and task_status:
        evidence_id = f"ev-{timestamp.replace(':', '').replace('-', '').replace('Z', 'Z')}-status-{uuid.uuid4().hex[:8]}"
        append_jsonl(
            workflow / "execution" / change_id / "agent-runs.jsonl",
            {
                "ts": timestamp,
                "change_id": change_id,
                "agent_id": agent_id or "main",
                "task_ids": [task_id],
                "event": "status_updated",
                "files": files_changed,
                "tests": tests,
                "review_findings": [],
                "status_after": task_status,
                "message": progress_message,
            },
        )
        append_jsonl(
            workflow / "evidence" / f"{change_id}.jsonl",
            {
                "ts": timestamp,
                "evidence_id": evidence_id,
                "change_id": change_id,
                "task_id": task_id,
                "kind": "status_update",
                "status": task_status,
                "message": progress_message,
                "files": files_changed,
                "tests": tests,
            },
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".", help="Project root containing .ai-workflow")
    parser.add_argument("--change-id", help="Change id; defaults to active change")
    parser.add_argument("--stage", choices=sorted(STAGES), help="Update state/current.json stage")
    parser.add_argument("--change-status", help="Update changes/index.json status; defaults to --stage when provided")
    parser.add_argument("--task-id", help="Task id to update in task-board.json")
    parser.add_argument("--task-status", choices=sorted(BOARD_STATUSES), help="Task board status")
    parser.add_argument("--agent-id", help="Agent id claiming or updating the task")
    parser.add_argument("--files-claimed", action="append", default=[], help="Comma-separated or repeated claimed files")
    parser.add_argument("--files-changed", action="append", default=[], help="Comma-separated or repeated changed files")
    parser.add_argument("--test", action="append", default=[], help='Test record as JSON or "command::result::summary"')
    parser.add_argument("--review-result", choices=["passed", "failed", "not_run", "partial"], help="Task self-review result")
    parser.add_argument("--review-finding", action="append", default=[], help="Review finding text")
    parser.add_argument("--note", action="append", default=[], help="Task note")
    parser.add_argument("--next-action", help="Next action for state/current.json or the task")
    parser.add_argument("--message", help="Progress/evidence message")
    parser.add_argument("--code-modified", action="store_true", help="Mark the task as having modified code")
    parser.add_argument("--handoff-question", help="Question/action for a user confirmation handoff")
    parser.add_argument("--handoff-context", help="Context for a user confirmation handoff")
    parser.add_argument("--handoff-next-step", help="Recommended next step for a user confirmation handoff")
    parser.add_argument("--no-activate", action="store_true", help="Do not mark this change as active")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    workflow = ensure_workflow(root)
    change_id = args.change_id or active_change_id(workflow)
    if not change_id:
        raise SystemExit("No change id provided and no active change found.")
    if args.task_status and not args.task_id:
        raise SystemExit("--task-status requires --task-id")

    files_claimed = parse_many(args.files_claimed)
    files_changed = parse_many(args.files_changed)
    tests = [parse_test(item) for item in args.test]
    board_update: dict[str, Any] | None = None

    if args.task_id and args.task_status:
        board_update = update_board_task(
            workflow=workflow,
            change_id=change_id,
            task_id=args.task_id,
            status=args.task_status,
            agent_id=args.agent_id,
            files_claimed=files_claimed,
            files_changed=files_changed,
            tests=tests,
            review_result=args.review_result,
            review_findings=args.review_finding,
            notes=args.note,
            next_action=args.next_action,
            code_modified=args.code_modified,
        )
        sync_tasks_file(workflow, change_id, board_update["task"])
        if args.task_status == "needs_user_confirmation":
            upsert_confirmation_handoff(workflow, change_id, args.task_id, args.handoff_question, args.handoff_context, args.handoff_next_step)

    change_status = args.change_status or args.stage
    update_current(workflow, change_id, args.stage, args.next_action if not args.task_id else None, args.no_activate)
    update_index(workflow, change_id, change_status, args.no_activate)
    append_events(workflow, change_id, args.stage, args.task_id, args.task_status, args.agent_id, files_changed, tests, args.message)

    print(
        json.dumps(
            {
                "ok": True,
                "change_id": change_id,
                "stage": args.stage,
                "change_status": change_status,
                "task_id": args.task_id,
                "task_status": args.task_status,
                "previous_task_status": board_update["previous_status"] if board_update else None,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
