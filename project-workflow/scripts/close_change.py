#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


INCOMPLETE_STATUSES = {"pending", "queued", "in_progress", "blocked", "needs_fix", "needs_review", "needs_user_confirmation"}


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def archive_month() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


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


def ensure_workflow(root: Path) -> Path:
    root = root.resolve()
    workflow = root / ".ai-workflow"
    if not workflow.exists():
        raise SystemExit("Missing .ai-workflow. Run init_project_workflow.py first.")
    try:
        workflow.resolve().relative_to(root)
    except ValueError as exc:
        raise SystemExit("Refusing to close workflow files outside the project root.") from exc
    return workflow


def active_change_id(workflow: Path) -> str | None:
    current = read_json(workflow / "state" / "current.json", {})
    return current.get("active_change_id") if isinstance(current, dict) else None


def run_git(root: Path, args: list[str]) -> str | None:
    try:
        result = subprocess.run(["git", *args], cwd=root, text=True, capture_output=True, timeout=5, check=False)
    except Exception:
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def collect_board(workflow: Path, change_id: str) -> dict[str, Any]:
    board = read_json(workflow / "execution" / change_id / "task-board.json", {})
    return board if isinstance(board, dict) else {}


def collect_change_mode(workflow: Path, change_id: str, board: dict[str, Any]) -> str:
    candidates = [board.get("flow_mode")]
    for path in [
        workflow / "tasks" / change_id / "tasks.json",
        workflow / "requirements" / change_id / "clarification.json",
        workflow / "prds" / change_id / "prd.json",
        workflow / "proposals" / change_id / "proposal.json",
    ]:
        data = read_json(path, {})
        if isinstance(data, dict):
            candidates.append(data.get("mode"))
    index = read_json(workflow / "changes" / "index.json", {})
    if isinstance(index, dict):
        for item in index.get("changes", []):
            if isinstance(item, dict) and item.get("change_id") == change_id:
                candidates.append(item.get("mode"))
                break
    for candidate in candidates:
        if candidate in {"lite", "full"}:
            return candidate
    return "unknown"


def collect_changed_files(board: dict[str, Any]) -> list[str]:
    files: set[str] = set()
    for task in board.get("tasks", []):
        result = task.get("result") if isinstance(task.get("result"), dict) else {}
        files.update(result.get("files_changed", []))
    return sorted(files)


def collect_artifacts(workflow: Path, change_id: str) -> list[str]:
    candidates = [
        f".ai-workflow/prds/{change_id}/prd.json",
        f".ai-workflow/proposals/{change_id}/proposal.json",
        f".ai-workflow/design/{change_id}/design.json",
        f".ai-workflow/plans/{change_id}/plan.md",
        f".ai-workflow/tasks/{change_id}/tasks.json",
        f".ai-workflow/execution/{change_id}/final-summary.json",
        f".ai-workflow/verification/{change_id}/verification.json",
        f".ai-workflow/review/{change_id}/review.json",
        f".ai-workflow/rollback/{change_id}/rollback.json",
        f".ai-workflow/evidence/{change_id}.jsonl",
    ]
    return [item for item in candidates if (workflow.parent / item).exists()]


def collect_tests(board: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    run: list[dict[str, Any]] = []
    not_run: list[dict[str, Any]] = []
    for task in board.get("tasks", []):
        result = task.get("result") if isinstance(task.get("result"), dict) else {}
        for test in result.get("tests", []):
            item = dict(test)
            item.setdefault("task_id", task.get("id"))
            if item.get("result") == "not_run":
                not_run.append(item)
            else:
                run.append(item)
    return run, not_run


def collect_review_findings(board: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    review_results: list[str] = []
    findings: list[dict[str, Any]] = []
    for task in board.get("tasks", []):
        result = task.get("result") if isinstance(task.get("result"), dict) else {}
        review = result.get("review") if isinstance(result.get("review"), dict) else {}
        if review.get("result"):
            review_results.append(review["result"])
        for finding in review.get("findings", []):
            if isinstance(finding, dict):
                item = dict(finding)
                item.setdefault("task_id", task.get("id"))
                item.setdefault("severity", "medium")
                item.setdefault("file", None)
                item.setdefault("line", None)
                item.setdefault("issue", item.get("message") or item.get("summary") or "")
                item.setdefault("recommendation", "")
                findings.append(item)
            else:
                findings.append({"task_id": task.get("id"), "severity": "medium", "file": None, "line": None, "issue": str(finding), "recommendation": ""})
    if not review_results:
        return "not_run", findings
    if any(result == "failed" for result in review_results):
        return "failed", findings
    if all(result == "passed" for result in review_results):
        return "passed", findings
    return "partial", findings


def status_summary(board: dict[str, Any]) -> dict[str, list[str]]:
    summary: dict[str, list[str]] = {}
    for task in board.get("tasks", []):
        status = task.get("status") or "unknown"
        summary.setdefault(status, []).append(task.get("id"))
    return summary


def verification_status(board: dict[str, Any], tests_run: list[dict[str, Any]], tests_not_run: list[dict[str, Any]], review_status: str) -> tuple[str, dict[str, Any], dict[str, Any], dict[str, Any], list[str]]:
    summary = status_summary(board)
    incomplete = [task_id for status, ids in summary.items() if status in INCOMPLETE_STATUSES for task_id in ids]
    failed_tests = [test for test in tests_run if test.get("result") == "failed"]
    risks: list[str] = []
    if incomplete:
        risks.append(f"Incomplete tasks remain: {', '.join(incomplete)}")
    if not tests_run and not tests_not_run:
        risks.append("No command or test evidence was recorded.")
    if tests_not_run:
        risks.append("Some planned checks were not run.")
    if review_status in {"failed", "not_run", "partial"}:
        risks.append(f"Review status is {review_status}.")

    completeness = {"status": "failed" if incomplete else "passed", "notes": risks[:1] if incomplete else []}
    no_test_evidence = not tests_run and not tests_not_run
    correctness = {
        "status": "failed" if failed_tests else ("warning" if tests_not_run or no_test_evidence else "passed"),
        "notes": [test.get("summary") or test.get("command") for test in failed_tests] or (["Some tests were not run."] if tests_not_run else (["No command or test evidence was recorded."] if no_test_evidence else [])),
    }
    coherence = {"status": "failed" if review_status == "failed" else ("warning" if review_status in {"not_run", "partial"} else "passed"), "notes": [] if review_status == "passed" else [f"Review status is {review_status}."]}

    if completeness["status"] == "failed" or correctness["status"] == "failed" or coherence["status"] == "failed":
        status = "failed"
    elif correctness["status"] == "warning" or coherence["status"] == "warning":
        status = "passed_with_warnings"
    else:
        status = "passed"
    return status, completeness, correctness, coherence, risks


def build_final_summary(workflow: Path, change_id: str, board: dict[str, Any], tests_run: list[dict[str, Any]], tests_not_run: list[dict[str, Any]], review_status: str, changed_files: list[str]) -> dict[str, Any]:
    buckets = {
        "completed_tasks": [],
        "incomplete_tasks": [],
        "blocked_tasks": [],
        "needs_fix": [],
        "needs_review": [],
        "needs_user_confirmation": [],
    }
    for task in board.get("tasks", []):
        task_id = task.get("id")
        status = task.get("status")
        if status == "succeeded":
            buckets["completed_tasks"].append(task_id)
        elif status == "blocked":
            buckets["blocked_tasks"].append(task_id)
            buckets["incomplete_tasks"].append(task_id)
        elif status in {"needs_fix", "needs_review", "needs_user_confirmation"}:
            buckets[status].append(task_id)
            buckets["incomplete_tasks"].append(task_id)
        elif status not in {"skipped", None}:
            buckets["incomplete_tasks"].append(task_id)
    summary = {
        "schema_version": 2,
        "change_id": change_id,
        "updated_at": now(),
        **buckets,
        "changed_files": changed_files,
        "tests_run": tests_run,
        "tests_not_run": tests_not_run,
        "review_status": review_status,
        "recommended_next_prompt": "Continue code execution." if buckets["incomplete_tasks"] else "Change is ready to archive.",
        "notes": [],
    }
    write_json(workflow / "execution" / change_id / "final-summary.json", summary)
    return summary


def update_index(workflow: Path, change_id: str, status: str) -> None:
    path = workflow / "changes" / "index.json"
    index = read_json(path, {"schema_version": 2, "changes": []})
    if not isinstance(index, dict):
        index = {"schema_version": 2, "changes": []}
    changes = index.get("changes") if isinstance(index.get("changes"), list) else []
    for item in changes:
        if item.get("change_id") == change_id:
            item["status"] = status
            item["updated_at"] = now()
            break
    index["changes"] = changes
    index["active_change_id"] = None if status == "archived" else change_id
    index["updated_at"] = now()
    index["schema_version"] = 2
    write_json(path, index)


def update_current(workflow: Path, change_id: str, stage: str, next_action: str) -> None:
    write_json(
        workflow / "state" / "current.json",
        {
            "schema_version": 2,
            "updated_at": now(),
            "active_change_id": None if stage == "archived" else change_id,
            "stage": stage,
            "next_action": next_action,
            "blocked": stage == "blocked",
            "blockers": [],
        },
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".", help="Project root containing .ai-workflow")
    parser.add_argument("--change-id", help="Change id; defaults to active change")
    parser.add_argument("--outcome", choices=["completed", "abandoned", "superseded"], default="completed")
    parser.add_argument("--baseline-specs-updated", choices=["true", "false"], default="false")
    parser.add_argument("--force", action="store_true", help="Archive even when verification failed or incomplete tasks remain")
    parser.add_argument("--note", action="append", default=[], help="Archive note")
    args = parser.parse_args()
    if args.force and args.outcome == "completed":
        raise SystemExit("--force is only for intentional abandoned or superseded closure. Do not force a completed archive.")

    root = Path(args.root).resolve()
    workflow = ensure_workflow(root)
    change_id = args.change_id or active_change_id(workflow)
    if not change_id:
        raise SystemExit("No change id provided and no active change found.")

    board = collect_board(workflow, change_id)
    if args.outcome == "completed" and not board.get("tasks") and not args.force:
        raise SystemExit("Cannot close a completed change without task-board.json tasks. Create a task board or use --force for abandoned/superseded closure.")
    changed_files = collect_changed_files(board)
    tests_run, tests_not_run = collect_tests(board)
    review_status, findings = collect_review_findings(board)
    final_summary = build_final_summary(workflow, change_id, board, tests_run, tests_not_run, review_status, changed_files)
    status, completeness, correctness, coherence, risks = verification_status(board, tests_run, tests_not_run, review_status)

    verification = {
        "schema_version": 2,
        "change_id": change_id,
        "status": status,
        "completeness": completeness,
        "correctness": correctness,
        "coherence": coherence,
        "commands_run": tests_run,
        "commands_not_run": tests_not_run,
        "remaining_risks": risks,
    }
    write_json(workflow / "verification" / change_id / "verification.json", verification)

    review = {
        "schema_version": 2,
        "change_id": change_id,
        "status": "reviewed",
        "findings": findings,
    }
    write_json(workflow / "review" / change_id / "review.json", review)

    is_repo = run_git(root, ["rev-parse", "--is-inside-work-tree"]) == "true"
    rollback = {
        "schema_version": 2,
        "change_id": change_id,
        "strategy": "git-revert" if is_repo else ("manual" if changed_files else "not-needed"),
        "files_touched": changed_files,
        "steps": ["Use git revert or restore the listed files, then rerun verification."] if is_repo else (["Restore the listed files from backup or version control, then rerun verification."] if changed_files else []),
        "risks": ["Rollback was generated from workflow metadata; inspect local diff before executing destructive commands."] if changed_files else [],
        "verified": False,
    }
    write_json(workflow / "rollback" / change_id / "rollback.json", rollback)

    incomplete = final_summary.get("incomplete_tasks", [])
    if (status == "failed" or incomplete) and not args.force:
        update_index(workflow, change_id, "blocked")
        update_current(workflow, change_id, "blocked", "Resolve incomplete or failed tasks, then run close_change.py again.")
        append_jsonl(workflow / "state" / "progress.jsonl", {"ts": now(), "change_id": change_id, "stage": "blocked", "message": "Close change stopped because verification failed or tasks remain incomplete.", "files": []})
        print(json.dumps({"ok": False, "change_id": change_id, "status": status, "incomplete_tasks": incomplete, "message": "Not archived. Use --force only for intentional abandoned/superseded closure."}, ensure_ascii=False, indent=2))
        raise SystemExit(1)

    archive_path = workflow / "archive" / archive_month() / f"{change_id}.json"
    archive = {
        "schema_version": 2,
        "change_id": change_id,
        "mode": collect_change_mode(workflow, change_id, board),
        "archived_at": now(),
        "outcome": args.outcome,
        "artifacts": collect_artifacts(workflow, change_id),
        "files_changed": changed_files,
        "verification_summary": status,
        "rollback_file": f".ai-workflow/rollback/{change_id}/rollback.json",
        "baseline_specs_updated": args.baseline_specs_updated == "true",
        "notes": args.note,
    }
    write_json(archive_path, archive)
    update_index(workflow, change_id, "archived")
    update_current(workflow, change_id, "archived", "Start the next change or refresh project context.")
    append_jsonl(workflow / "state" / "progress.jsonl", {"ts": now(), "change_id": change_id, "stage": "archived", "message": "Change closed and archived.", "files": [f".ai-workflow/archive/{archive_month()}/{change_id}.json"]})

    print(json.dumps({"ok": True, "change_id": change_id, "verification_status": status, "archive": str(archive_path)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
