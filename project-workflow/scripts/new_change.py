#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.lower()).strip("-")
    return slug[:48] or "change"


def change_id_for(title: str) -> str:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return f"chg-{stamp}-{slugify(title)}"


def read_json(path: Path, default: dict) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return default
    return data if isinstance(data, dict) else default


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def touch(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(exist_ok=True)


def ensure_workflow(root: Path) -> Path:
    workflow = root / ".ai-workflow"
    if not workflow.exists():
        raise SystemExit("Missing .ai-workflow. Run init_project_workflow.py first.")
    try:
        workflow.resolve().relative_to(root.resolve())
    except ValueError as exc:
        raise SystemExit("Refusing to write workflow files outside the project root.") from exc
    return workflow


def update_index(workflow: Path, change_id: str, title: str, request: str, status: str, active: bool, mode: str) -> None:
    index_file = workflow / "changes" / "index.json"
    index = read_json(index_file, {"schema_version": 2, "changes": []})
    changes = [item for item in index.get("changes", []) if item.get("change_id") != change_id]
    created_at = now()
    changes.append(
        {
            "change_id": change_id,
            "title": title,
            "mode": mode,
            "status": status,
            "created_at": created_at,
            "updated_at": created_at,
            "request": request,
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
    index.update({"schema_version": 2, "updated_at": created_at, "changes": changes})
    if active:
        index["active_change_id"] = change_id
    write_json(index_file, index)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".", help="Project root containing .ai-workflow")
    parser.add_argument("--title", default="", help="Human title for the change")
    parser.add_argument("--request", default="", help="Original user request")
    parser.add_argument("--change-id", help="Explicit change id")
    parser.add_argument("--mode", choices=["lite", "full"], default="full", help="Workflow lane for this change")
    parser.add_argument("--grilling", choices=["auto", "true", "false"], default="auto")
    parser.add_argument("--no-activate", action="store_true", help="Do not mark this change active")
    parser.add_argument("--force", action="store_true", help="Overwrite existing scaffold files for this change")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    workflow = ensure_workflow(root)
    title = args.title or args.request or "Untitled change"
    change_id = args.change_id or change_id_for(title)
    active = not args.no_activate
    generated_at = now()
    existing_marker = workflow / "requirements" / change_id / "clarification.json"
    if existing_marker.exists() and not args.force:
        raise SystemExit(f"Change already exists: {change_id}. Use --force to overwrite scaffold files.")

    paths = {
        "requirements": workflow / "requirements" / change_id,
        "prds": workflow / "prds" / change_id,
        "proposals": workflow / "proposals" / change_id,
        "spec_deltas": workflow / "spec-deltas" / change_id,
        "design": workflow / "design" / change_id,
        "decisions": workflow / "decisions" / change_id,
        "plans": workflow / "plans" / change_id,
        "tasks": workflow / "tasks" / change_id,
        "execution": workflow / "execution" / change_id,
        "review": workflow / "review" / change_id,
        "verification": workflow / "verification" / change_id,
        "rollback": workflow / "rollback" / change_id,
    }
    for path in paths.values():
        path.mkdir(parents=True, exist_ok=True)

    grilling_used = args.grilling == "true"
    write_json(
        paths["requirements"] / "clarification.json",
        {
            "schema_version": 2,
            "change_id": change_id,
            "mode": args.mode,
            "user_request": args.request,
            "goal": "",
            "scope": [],
            "non_goals": [],
            "questions_asked": [],
            "grilling_used": grilling_used,
            "grilling_summary": {"resolved_questions": [], "open_questions": [], "codebase_answered_questions": []},
            "acceptance_criteria": [],
            "constraints": [],
            "risks": [],
            "status": "draft",
        },
    )
    if grilling_used:
        touch(paths["requirements"] / "grilling.jsonl")

    if args.mode == "full":
        write_json(
            paths["prds"] / "prd.json",
            {
                "schema_version": 2,
                "change_id": change_id,
                "mode": args.mode,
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

    if args.mode == "full":
        write_json(
            paths["proposals"] / "proposal.json",
            {
                "schema_version": 2,
                "change_id": change_id,
                "mode": args.mode,
                "status": "draft",
                "why": "",
                "what_changes": [],
                "capabilities": {"new": [], "modified": [], "removed": []},
                "impact": {"code": [], "apis": [], "data": [], "dependencies": [], "users": []},
                "non_goals": [],
                "spec_delta_required": None,
            },
        )
        write_json(
            paths["design"] / "design.json",
            {
                "schema_version": 2,
                "change_id": change_id,
                "mode": args.mode,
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
    if args.mode == "full":
        (paths["plans"] / "plan.md").write_text(
            f"# Plan: {title}\n\n## Objective\n\n## Current Understanding\n\n## Implementation Plan\n\n## Verification Plan\n\n## Rollback Summary\n\n## Open Questions\n",
            encoding="utf-8",
        )
    write_json(paths["tasks"] / "tasks.json", {"schema_version": 2, "change_id": change_id, "mode": args.mode, "status": "draft", "tasks": []})
    write_json(paths["execution"] / "handoffs.json", {"schema_version": 2, "change_id": change_id, "updated_at": generated_at, "items": []})
    touch(paths["execution"] / "agent-runs.jsonl")
    touch(workflow / "evidence" / f"{change_id}.jsonl")

    update_index(workflow, change_id, title, args.request, "draft", active, args.mode)
    if active:
        next_action = (
            "Clarify the small change, write 1-3 tasks, then collect evidence before editing."
            if args.mode == "lite"
            else "Clarify requirements, write PRD/proposal/spec/design artifacts, then plan tasks."
        )
        write_json(
            workflow / "state" / "current.json",
            {
                "schema_version": 2,
                "updated_at": generated_at,
                "active_change_id": change_id,
                "stage": "grilling" if grilling_used else "exploring",
                "next_action": next_action,
                "blocked": False,
                "blockers": [],
            },
        )

    print(json.dumps({"change_id": change_id, "mode": args.mode, "workflow": str(workflow), "active": active}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
