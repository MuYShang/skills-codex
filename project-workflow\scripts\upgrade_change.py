#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def read_json(path: Path, default: Any) -> Any:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return default
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {path}: {exc.msg} at line {exc.lineno}, column {exc.colno}") from exc
    return data if isinstance(data, type(default)) else default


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
        raise SystemExit("Refusing to upgrade workflow files outside the project root.") from exc
    return workflow


def active_change_id(workflow: Path) -> str | None:
    current = read_json(workflow / "state" / "current.json", {})
    return current.get("active_change_id") if isinstance(current, dict) else None


def update_mode_json(path: Path, change_id: str, mode: str, field: str = "mode") -> None:
    if not path.exists():
        return
    data = read_json(path, {})
    if not isinstance(data, dict):
        return
    data.setdefault("schema_version", 2)
    data.setdefault("change_id", change_id)
    data[field] = mode
    data["updated_at"] = now()
    write_json(path, data)


def ensure_prd(workflow: Path, change_id: str) -> None:
    path = workflow / "prds" / change_id / "prd.json"
    if path.exists():
        update_mode_json(path, change_id, "full")
        return
    write_json(
        path,
        {
            "schema_version": 2,
            "change_id": change_id,
            "mode": "full",
            "required": True,
            "status": "draft",
            "problem": "",
            "goals": [],
            "users": [],
            "user_stories": [],
            "scope": [],
            "non_goals": [],
            "acceptance_criteria": [],
            "metrics": [],
            "constraints": [],
            "risks": [],
            "dependencies": [],
            "open_questions": [],
        },
    )


def ensure_proposal(workflow: Path, change_id: str) -> None:
    path = workflow / "proposals" / change_id / "proposal.json"
    if path.exists():
        update_mode_json(path, change_id, "full")
        return
    write_json(
        path,
        {
            "schema_version": 2,
            "change_id": change_id,
            "mode": "full",
            "status": "draft",
            "why": "",
            "what_changes": [],
            "capabilities": {"new": [], "modified": [], "removed": []},
            "impact": {"code": [], "apis": [], "data": [], "dependencies": [], "users": []},
            "non_goals": [],
            "spec_delta_required": None,
        },
    )


def ensure_design(workflow: Path, change_id: str) -> None:
    path = workflow / "design" / change_id / "design.json"
    if path.exists():
        update_mode_json(path, change_id, "full")
        return
    write_json(
        path,
        {
            "schema_version": 2,
            "change_id": change_id,
            "mode": "full",
            "required": False,
            "context": "",
            "goals": [],
            "non_goals": [],
            "decisions": [],
            "risks": [],
            "migration": [],
            "open_questions": [],
        },
    )


def ensure_plan(workflow: Path, change_id: str, title: str) -> None:
    path = workflow / "plans" / change_id / "plan.md"
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"# Plan: {title}\n\n## Objective\n\n## Current Understanding\n\n## Implementation Plan\n\n## Verification Plan\n\n## Rollback Summary\n\n## Open Questions\n",
        encoding="utf-8",
    )


def update_index(workflow: Path, change_id: str) -> str:
    path = workflow / "changes" / "index.json"
    index = read_json(path, {"schema_version": 2, "changes": []})
    changes = [item for item in index.get("changes", []) if isinstance(item, dict)] if isinstance(index.get("changes"), list) else []
    title = change_id
    found = False
    for item in changes:
        if item.get("change_id") == change_id:
            found = True
            item["mode"] = "full"
            item["updated_at"] = now()
            title = item.get("title") or title
            paths = item.get("paths") if isinstance(item.get("paths"), dict) else {}
            paths.update(
                {
                    "prd": f".ai-workflow/prds/{change_id}/prd.json",
                    "proposal": f".ai-workflow/proposals/{change_id}/proposal.json",
                    "design": f".ai-workflow/design/{change_id}/design.json",
                    "plan": f".ai-workflow/plans/{change_id}/plan.md",
                    "tasks": f".ai-workflow/tasks/{change_id}/tasks.json",
                    "execution": f".ai-workflow/execution/{change_id}/task-board.json",
                }
            )
            item["paths"] = paths
            break
    if not found:
        changes.append(
            {
                "change_id": change_id,
                "title": title,
                "mode": "full",
                "status": "draft",
                "created_at": now(),
                "updated_at": now(),
                "request": "",
                "paths": {
                    "clarification": f".ai-workflow/requirements/{change_id}/clarification.json",
                    "prd": f".ai-workflow/prds/{change_id}/prd.json",
                    "proposal": f".ai-workflow/proposals/{change_id}/proposal.json",
                    "design": f".ai-workflow/design/{change_id}/design.json",
                    "plan": f".ai-workflow/plans/{change_id}/plan.md",
                    "tasks": f".ai-workflow/tasks/{change_id}/tasks.json",
                    "execution": f".ai-workflow/execution/{change_id}/task-board.json",
                },
            }
        )
    index["schema_version"] = 2
    index["updated_at"] = now()
    index["changes"] = changes
    write_json(path, index)
    return title


def update_current(workflow: Path, change_id: str) -> None:
    path = workflow / "state" / "current.json"
    current = read_json(path, {})
    if not isinstance(current, dict):
        current = {}
    current.setdefault("schema_version", 2)
    current["updated_at"] = now()
    current["active_change_id"] = change_id
    current["stage"] = "prd"
    current["next_action"] = "Complete PRD, proposal, specs/design as needed, then update plan and tasks."
    current["blocked"] = False
    current.setdefault("blockers", [])
    write_json(path, current)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".", help="Project root containing .ai-workflow")
    parser.add_argument("--change-id", help="Change id; defaults to active change")
    parser.add_argument("--to", choices=["full"], default="full", help="Target lane")
    parser.add_argument("--no-activate", action="store_true", help="Do not mark this change active")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    workflow = ensure_workflow(root)
    change_id = args.change_id or active_change_id(workflow)
    if not change_id:
        raise SystemExit("No change id provided and no active change found.")

    title = update_index(workflow, change_id)
    for folder in ["prds", "proposals", "design", "plans", "tasks", "spec-deltas"]:
        (workflow / folder / change_id).mkdir(parents=True, exist_ok=True)
    ensure_prd(workflow, change_id)
    ensure_proposal(workflow, change_id)
    ensure_design(workflow, change_id)
    ensure_plan(workflow, change_id, title)
    update_mode_json(workflow / "requirements" / change_id / "clarification.json", change_id, "full")
    update_mode_json(workflow / "tasks" / change_id / "tasks.json", change_id, "full")
    update_mode_json(workflow / "execution" / change_id / "task-board.json", change_id, "full", field="flow_mode")
    if not args.no_activate:
        update_current(workflow, change_id)

    files = [
        f".ai-workflow/prds/{change_id}/prd.json",
        f".ai-workflow/proposals/{change_id}/proposal.json",
        f".ai-workflow/design/{change_id}/design.json",
        f".ai-workflow/plans/{change_id}/plan.md",
        f".ai-workflow/tasks/{change_id}/tasks.json",
    ]
    append_jsonl(workflow / "state" / "progress.jsonl", {"ts": now(), "change_id": change_id, "stage": "prd", "message": "Change upgraded to full lane.", "files": files})
    print(json.dumps({"ok": True, "change_id": change_id, "mode": "full", "files": files}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
