#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


RESULTS = {"passed", "failed", "not_run", "partial", "unknown"}
KINDS = {"command", "test", "review", "manual", "artifact", "risk", "rollback", "note"}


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


def ensure_workflow(root: Path) -> Path:
    root = root.resolve()
    workflow = root / ".ai-workflow"
    if not workflow.exists():
        raise SystemExit("Missing .ai-workflow. Run init_project_workflow.py first.")
    try:
        workflow.resolve().relative_to(root)
    except ValueError as exc:
        raise SystemExit("Refusing to record evidence outside the project root.") from exc
    return workflow


def active_change_id(workflow: Path) -> str | None:
    current = read_json(workflow / "state" / "current.json", {})
    return current.get("active_change_id") if isinstance(current, dict) else None


def normalize_result(result: str | None, exit_code: int | None) -> str:
    if result:
        if result not in RESULTS:
            raise SystemExit(f"Unknown result: {result}")
        return result
    if exit_code is None:
        return "unknown"
    return "passed" if exit_code == 0 else "failed"


def attach_to_board(workflow: Path, change_id: str, task_id: str, event: dict[str, Any], attach_as: str) -> None:
    board_file = workflow / "execution" / change_id / "task-board.json"
    board = read_json(board_file, {})
    if not isinstance(board, dict):
        raise SystemExit("Missing or invalid task-board.json; cannot attach evidence to a task.")
    tasks = board.get("tasks") if isinstance(board.get("tasks"), list) else []
    task = next((item for item in tasks if item.get("id") == task_id), None)
    if task is None:
        raise SystemExit(f"Task {task_id} was not found in task-board.json")
    result = task.get("result") if isinstance(task.get("result"), dict) else {}
    task["result"] = result
    result.setdefault("tests", [])
    result.setdefault("review", {"result": "not_run", "findings": []})
    result.setdefault("notes", [])

    if attach_as in {"test", "command"}:
        result["tests"].append(
            {
                "command": event.get("command") or event.get("message") or event["kind"],
                "result": event["result"],
                "summary": event.get("summary") or event.get("stdout_summary") or "",
                "evidence_id": event["evidence_id"],
                "exit_code": event.get("exit_code"),
                "duration_ms": event.get("duration_ms"),
            }
        )
    elif attach_as == "review":
        review = result.get("review") if isinstance(result.get("review"), dict) else {"result": "not_run", "findings": []}
        review["result"] = event["result"]
        if event.get("summary"):
            findings = review.get("findings") if isinstance(review.get("findings"), list) else []
            findings.append({"severity": "medium", "issue": event["summary"], "evidence_id": event["evidence_id"]})
            review["findings"] = findings
        result["review"] = review
    elif attach_as == "note":
        result["notes"].append({"message": event.get("summary") or event.get("message") or "", "evidence_id": event["evidence_id"]})
    else:
        raise SystemExit(f"Unknown attach mode: {attach_as}")

    board["updated_at"] = now()
    write_json(board_file, board)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".", help="Project root containing .ai-workflow")
    parser.add_argument("--change-id", help="Change id; defaults to active change")
    parser.add_argument("--task-id", help="Optional task id this evidence belongs to")
    parser.add_argument("--agent-id", default="main", help="Agent id that produced the evidence")
    parser.add_argument("--kind", choices=sorted(KINDS), default="command")
    parser.add_argument("--command", help="Command or check that was run")
    parser.add_argument("--result", choices=sorted(RESULTS), help="Evidence result")
    parser.add_argument("--exit-code", type=int, help="Process exit code")
    parser.add_argument("--duration-ms", type=int, help="Command duration in milliseconds")
    parser.add_argument("--summary", default="", help="Short result summary")
    parser.add_argument("--stdout-summary", default="", help="Short stdout summary")
    parser.add_argument("--stderr-summary", default="", help="Short stderr summary")
    parser.add_argument("--file", action="append", default=[], help="Comma-separated or repeated related files")
    parser.add_argument("--artifact", action="append", default=[], help="Comma-separated or repeated related artifacts")
    parser.add_argument("--attach-to-task-as", choices=["command", "test", "review", "note"], help="Also attach this evidence to the task board result")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    workflow = ensure_workflow(root)
    change_id = args.change_id or active_change_id(workflow)
    if not change_id:
        raise SystemExit("No change id provided and no active change found.")
    if args.attach_to_task_as and not args.task_id:
        raise SystemExit("--attach-to-task-as requires --task-id")

    timestamp = now()
    evidence_id = f"ev-{timestamp.replace(':', '').replace('-', '').replace('Z', 'Z')}-{args.kind}-{uuid.uuid4().hex[:8]}"
    result = normalize_result(args.result, args.exit_code)
    event = {
        "ts": timestamp,
        "evidence_id": evidence_id,
        "change_id": change_id,
        "task_id": args.task_id,
        "agent_id": args.agent_id,
        "kind": args.kind,
        "command": args.command,
        "result": result,
        "exit_code": args.exit_code,
        "duration_ms": args.duration_ms,
        "summary": args.summary,
        "stdout_summary": args.stdout_summary,
        "stderr_summary": args.stderr_summary,
        "files": parse_many(args.file),
        "artifacts": parse_many(args.artifact),
    }

    append_jsonl(workflow / "evidence" / f"{change_id}.jsonl", event)
    append_jsonl(
        workflow / "state" / "progress.jsonl",
        {
            "ts": timestamp,
            "change_id": change_id,
            "stage": "evidence",
            "message": args.summary or args.command or f"Recorded {args.kind} evidence.",
            "files": event["files"],
        },
    )
    if args.task_id:
        append_jsonl(
            workflow / "execution" / change_id / "agent-runs.jsonl",
            {
                "ts": timestamp,
                "change_id": change_id,
                "agent_id": args.agent_id,
                "task_ids": [args.task_id],
                "event": f"evidence:{args.kind}",
                "files": event["files"],
                "tests": [
                    {
                        "command": args.command,
                        "result": result,
                        "summary": args.summary,
                        "evidence_id": evidence_id,
                    }
                ]
                if args.kind in {"command", "test"}
                else [],
                "review_findings": [args.summary] if args.kind == "review" and args.summary else [],
                "status_after": None,
                "message": args.summary or args.command or f"Recorded {args.kind} evidence.",
            },
        )
    if args.attach_to_task_as:
        attach_to_board(workflow, change_id, args.task_id, event, args.attach_to_task_as)

    print(json.dumps({"ok": True, "change_id": change_id, "evidence_id": evidence_id, "evidence_file": str(workflow / "evidence" / f"{change_id}.jsonl")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
