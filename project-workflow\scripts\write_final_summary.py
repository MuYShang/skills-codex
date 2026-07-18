#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def read_json(path: Path, default: dict) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return default
    return data if isinstance(data, dict) else default


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def active_change_id(workflow: Path) -> str | None:
    current = read_json(workflow / "state" / "current.json", {})
    return current.get("active_change_id")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".", help="Project root containing .ai-workflow")
    parser.add_argument("--change-id", help="Change id; defaults to active change")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    workflow = root / ".ai-workflow"
    change_id = args.change_id or active_change_id(workflow)
    if not change_id:
        raise SystemExit("No change id provided and no active change found.")

    board = read_json(workflow / "execution" / change_id / "task-board.json", {})
    tasks = board.get("tasks", [])
    changed_files: set[str] = set()
    tests_run: list[dict] = []
    tests_not_run: list[dict] = []
    review_results: list[str] = []

    buckets = {
        "completed_tasks": [],
        "incomplete_tasks": [],
        "blocked_tasks": [],
        "needs_fix": [],
        "needs_review": [],
        "needs_user_confirmation": [],
    }

    for task in tasks:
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

        result = task.get("result", {})
        changed_files.update(result.get("files_changed", []))
        for test in result.get("tests", []):
            if test.get("result") == "not_run":
                tests_not_run.append(test)
            else:
                tests_run.append(test)
        review = result.get("review", {})
        if review.get("result"):
            review_results.append(review["result"])

    if not review_results:
        review_status = "not_run"
    elif all(result == "passed" for result in review_results):
        review_status = "passed"
    elif any(result == "failed" for result in review_results):
        review_status = "failed"
    else:
        review_status = "partial"

    summary = {
        "schema_version": 2,
        "change_id": change_id,
        "updated_at": now(),
        **buckets,
        "changed_files": sorted(changed_files),
        "tests_run": tests_run,
        "tests_not_run": tests_not_run,
        "review_status": review_status,
        "recommended_next_prompt": "Continue code execution." if buckets["incomplete_tasks"] else "Verify and archive the change.",
        "notes": [],
    }
    out = workflow / "execution" / change_id / "final-summary.json"
    write_json(out, summary)
    print(json.dumps({"change_id": change_id, "final_summary": str(out)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
