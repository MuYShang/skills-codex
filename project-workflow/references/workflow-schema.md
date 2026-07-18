# Project Workflow Schema

All files are UTF-8. JSON files are pretty-printed with two spaces. JSONL files contain one compact JSON object per line.

Use relative project paths inside workflow artifacts unless an absolute path is necessary. Use the same `change_id` across PRD, proposal, clarification, spec deltas, design, decisions, plan, tasks, review, verification, rollback, archive, and evidence.

## .ai-workflow/config.json

```json
{
  "schema_version": 2,
  "workflow": "project-workflow",
  "project_root": "absolute/project/root",
  "workflow_root": "absolute/project/root/.ai-workflow",
  "markdown_allowed": ["plans/**/plan.md", "decisions/**/*.md"],
  "rules": {
    "use_grilling_for_ambiguous_requirements": true,
    "use_grilling_for_high_risk_changes": true,
    "require_plan_before_apply": false,
    "require_plan_before_apply_for_full_lane": true,
    "require_task_board_before_code_changes": true,
    "require_verification_before_complete": true,
    "require_rollback_before_complete": true,
    "forbid_in_progress_tasks_at_turn_end": true,
    "project_local_only": true,
    "prefer_status_update_script": true,
    "prefer_evidence_script": true,
    "prefer_close_change_script": true,
    "prefer_refresh_context_script": true,
    "require_parallel_groups_in_task_board": true,
    "allow_direct_lane_without_artifacts": true,
    "allow_lite_lane_minimal_artifacts": true,
    "require_prd_for_full_lane": true,
    "check_skill_dependencies_on_init": true,
    "install_missing_bundled_skills_on_init": true
  }
}
```

## context/project.json

```json
{
  "schema_version": 2,
  "generated_at": "ISO-8601",
  "root": "absolute/path",
  "project_name": "name",
  "git": {"is_repo": true, "branch": "main", "status": "clean"},
  "summary": {
    "description": "unknown",
    "primary_languages": ["TypeScript"],
    "frameworks": [],
    "package_managers": ["pnpm"]
  }
}
```

## context/inventory.json

`scripts/refresh_context.py` and `scripts/init_project_workflow.py` write this project inventory.

```json
{
  "schema_version": 2,
  "generated_at": "ISO-8601",
  "important_files": ["package.json"],
  "source_dirs": ["src"],
  "test_dirs": ["tests"],
  "doc_dirs": ["docs"],
  "config_files": ["tsconfig.json"],
  "ignored_dirs": ["node_modules"],
  "language_counts": {"TypeScript": 10},
  "total_files_sampled": 100,
  "source_files_sampled": 10
}
```

## context/skill-dependencies.json

`scripts/init_project_workflow.py` writes this after checking optional project-workflow skill and plugin dependencies. Bundled skills can be installed automatically into `$CODEX_HOME/skills`; plugins are reported because connector installation and account authorization must happen in Codex.

```json
{
  "schema_version": 2,
  "checked_at": "ISO-8601",
  "project_root": "absolute/path",
  "codex_home": "absolute/path/to/.codex",
  "skills_root": "absolute/path/to/.codex/skills",
  "install_missing_skills": true,
  "installed_from_bundle": ["grill-me"],
  "missing_required": [],
  "missing_optional": [],
  "skills": [
    {
      "name": "grill-me",
      "optional": true,
      "purpose": "...",
      "status": "installed|missing|missing_bundle|invalid_bundle|already_exists",
      "installed_path": "absolute/path/to/.codex/skills/grill-me",
      "bundle_path": "dependencies/bundled-skills/grill-me"
    }
  ],
  "plugins": [
    {
      "name": "GitHub",
      "id": "github@openai-curated-remote",
      "optional": true,
      "auto_install": false,
      "purpose": "...",
      "status": "installed_or_cached|missing|unknown",
      "note": "..."
    }
  ],
  "restart_required": true
}
```

## changes/index.json

This is the project-local index of all known changes. `scripts/new_change.py` updates it.

```json
{
  "schema_version": 2,
  "updated_at": "ISO-8601",
  "active_change_id": "chg-...",
  "changes": [
    {
      "change_id": "chg-...",
      "title": "Add login rate limit",
      "mode": "lite|full",
      "status": "draft|exploring|grilling|proposed|specified|designed|planned|applying|verifying|reviewing|rollback-ready|blocked|complete|archived",
      "created_at": "ISO-8601",
      "updated_at": "ISO-8601",
      "request": "...",
      "paths": {
        "clarification": ".ai-workflow/requirements/chg-.../clarification.json",
        "prd": ".ai-workflow/prds/chg-.../prd.json",
        "proposal": ".ai-workflow/proposals/chg-.../proposal.json",
        "design": ".ai-workflow/design/chg-.../design.json",
        "plan": ".ai-workflow/plans/chg-.../plan.md",
        "tasks": ".ai-workflow/tasks/chg-.../tasks.json",
        "execution": ".ai-workflow/execution/chg-.../task-board.json"
      }
    }
  ]
}
```

## prds/<change-id>/prd.json

Use this in full lane or when the user explicitly asks for PRD/product breakdown. Lite lane usually omits this file unless the work is upgraded.

```json
{
  "schema_version": 2,
  "change_id": "chg-...",
  "mode": "lite|full",
  "required": true,
  "status": "draft|ready|skipped",
  "problem": "...",
  "goals": ["..."],
  "users": ["..."],
  "user_stories": ["As a user, I want ... so that ..."],
  "scope": ["..."],
  "non_goals": ["..."],
  "acceptance_criteria": ["..."],
  "metrics": ["..."],
  "constraints": ["..."],
  "risks": ["..."],
  "dependencies": ["..."],
  "open_questions": []
}
```

## specs/index.json

```json
{
  "schema_version": 2,
  "updated_at": "ISO-8601",
  "capabilities": [
    {
      "id": "user-auth",
      "file": ".ai-workflow/specs/user-auth.json",
      "purpose": "Authentication behavior"
    }
  ]
}
```

## specs/<capability>.json

```json
{
  "schema_version": 2,
  "capability": "user-auth",
  "purpose": "Authentication behavior",
  "requirements": [
    {
      "id": "req-login",
      "title": "User login",
      "statement": "The system SHALL authenticate users with valid credentials.",
      "scenarios": [
        {
          "id": "scn-valid-login",
          "title": "Valid credentials",
          "given": ["a registered user"],
          "when": ["the user submits valid credentials"],
          "then": ["the user is authenticated"]
        }
      ]
    }
  ]
}
```

## proposals/<change-id>/proposal.json

```json
{
  "schema_version": 2,
  "change_id": "chg-...",
  "mode": "lite|full",
  "status": "proposed",
  "why": "...",
  "what_changes": ["..."],
  "capabilities": {
    "new": [{"id": "capability-name", "description": "..."}],
    "modified": [{"id": "existing-capability", "description": "..."}],
    "removed": []
  },
  "impact": {
    "code": ["..."],
    "apis": [],
    "data": [],
    "dependencies": [],
    "users": []
  },
  "non_goals": ["..."],
  "spec_delta_required": true
}
```

## requirements/<change-id>/clarification.json

```json
{
  "schema_version": 2,
  "change_id": "chg-...",
  "mode": "lite|full",
  "user_request": "...",
  "goal": "...",
  "scope": ["..."],
  "non_goals": ["..."],
  "questions_asked": [{"question": "...", "answer": "..."}],
  "grilling_used": true,
  "grilling_summary": {
    "resolved_questions": ["..."],
    "open_questions": ["..."],
    "codebase_answered_questions": ["..."]
  },
  "acceptance_criteria": ["..."],
  "constraints": ["..."],
  "risks": ["..."],
  "status": "clarified"
}
```

## requirements/<change-id>/grilling.jsonl

Use this when requirement confirmation uses the grilling style. Record one compact JSON object per question, answer, or codebase-resolved clarification.

```json
{
  "ts": "ISO-8601",
  "change_id": "chg-...",
  "turn": 1,
  "question": "Should failed login attempts be counted by account, IP, or both?",
  "recommended_answer": "Use both account and IP thresholds to reduce credential-stuffing risk.",
  "user_answer": "Use both, but keep thresholds configurable.",
  "resolved": true,
  "source": "user|codebase|inference",
  "writes_to": ["acceptance_criteria", "constraints", "risks"],
  "follow_up_required": false
}
```

If the answer comes from code inspection instead of the user, set `source` to `codebase`, put the discovered answer in `user_answer`, and include the relevant files in `writes_to` or an optional `files` array.

## spec-deltas/<change-id>/<capability>.json

```json
{
  "schema_version": 2,
  "change_id": "chg-...",
  "capability": "user-auth",
  "operations": [
    {
      "type": "ADDED",
      "requirement": {
        "id": "req-login-rate-limit",
        "title": "Login rate limiting",
        "statement": "The system SHALL rate-limit repeated failed login attempts.",
        "scenarios": [
          {
            "id": "scn-rate-limit",
            "title": "Repeated failures",
            "given": ["an IP with repeated failed login attempts"],
            "when": ["the threshold is exceeded"],
            "then": ["new attempts are temporarily blocked"]
          }
        ]
      }
    }
  ]
}
```

Allowed operation types: `ADDED`, `MODIFIED`, `REMOVED`, `RENAMED`.

For `MODIFIED`, include the full updated requirement, not a partial patch. For `REMOVED`, include `reason` and `migration`. For `RENAMED`, include `from` and `to`.

## design/<change-id>/design.json

```json
{
  "schema_version": 2,
  "change_id": "chg-...",
  "mode": "lite|full",
  "required": true,
  "context": "...",
  "goals": ["..."],
  "non_goals": ["..."],
  "decisions": [
    {
      "id": "D1",
      "decision": "...",
      "rationale": "...",
      "alternatives": ["..."]
    }
  ],
  "risks": [{"risk": "...", "mitigation": "..."}],
  "migration": ["..."],
  "open_questions": []
}
```

## tasks/<change-id>/tasks.json

```json
{
  "schema_version": 2,
  "change_id": "chg-...",
  "mode": "lite|full",
  "status": "planned",
  "tasks": [
    {
      "id": "T1",
      "title": "...",
      "status": "pending",
      "execution_status": "pending",
      "risk": "low|medium|high|critical",
      "depends_on": [],
      "files": ["path/to/file"],
      "steps": ["..."],
      "verification": ["..."],
      "rollback": ["..."]
    }
  ]
}
```

Task statuses in `tasks.json`: `pending`, `in_progress`, `blocked`, `done`, `skipped`.

`execution_status` mirrors the detailed live status from `execution/<change-id>/task-board.json` when `scripts/update_change_status.py` is used: `pending`, `queued`, `in_progress`, `succeeded`, `needs_fix`, `needs_review`, `needs_user_confirmation`, `blocked`, or `skipped`.

Risk levels:

- `low`: may run in parallel when dependencies and claimed files do not overlap
- `medium`: may run in parallel only after checking file and behavior dependencies
- `high`: execute sequentially under the main agent
- `critical`: ask the user before execution

## execution/<change-id>/task-board.json

This file is the live execution board used when code changes begin. It prevents task ownership confusion across parallel agents and preserves what is done, active, pending, blocked, or waiting for user input.

`flow_mode` is the workflow lane (`lite` or `full`). `mode` is the execution strategy (`parallel` or `sequential`).

```json
{
  "schema_version": 2,
  "change_id": "chg-...",
  "updated_at": "ISO-8601",
  "flow_mode": "lite|full",
  "mode": "parallel|sequential",
  "parallel_plan": [
    {
      "group": "G1",
      "task_ids": ["T1", "T2"],
      "reason": "parallel-safe batch"
    }
  ],
  "warnings": [],
  "summary": {
    "succeeded": ["T1"],
    "in_progress": ["T2"],
    "pending": ["T3"],
    "queued": [],
    "blocked": [],
    "needs_fix": [],
    "needs_review": [],
    "needs_user_confirmation": [],
    "skipped": []
  },
  "tasks": [
    {
      "id": "T1",
      "title": "...",
      "status": "succeeded|queued|in_progress|pending|blocked|needs_fix|needs_review|needs_user_confirmation|skipped",
      "risk": "low|medium|high|critical",
      "depends_on": [],
      "planned_files": ["path/to/file"],
      "assigned_agent": "agent-1",
      "claim_token": "agent-1:T1:ISO-8601",
      "parallel_group": "G1",
      "files_claimed": ["path/to/file"],
      "started_at": "ISO-8601",
      "completed_at": "ISO-8601",
      "attempts": 1,
      "result": {
        "code_modified": true,
        "files_changed": ["path/to/file"],
        "tests": [{"command": "...", "result": "passed|failed|not_run", "summary": "..."}],
        "review": {"result": "passed|failed|not_run", "findings": []},
        "notes": []
      },
      "next_action": null
    }
  ]
}
```

Execution statuses:

- `pending`: not started
- `queued`: selected for execution but not yet editing
- `in_progress`: currently claimed by an agent
- `succeeded`: implementation, tests, and task review passed
- `needs_fix`: tests or review failed; another fix pass is required
- `needs_review`: code changed but review has not passed
- `needs_user_confirmation`: user decision is needed before continuing
- `blocked`: cannot continue because of missing context, dependency, conflict, or unsafe operation
- `skipped`: intentionally not done; reason must be recorded in `result.notes`

## execution/<change-id>/agent-runs.jsonl

One compact JSON object per agent action or task attempt.

```json
{
  "ts": "ISO-8601",
  "change_id": "chg-...",
  "agent_id": "agent-1",
  "task_ids": ["T1"],
  "event": "claimed|modified|tested|reviewed|fixed|completed|blocked",
  "files": ["path/to/file"],
  "tests": [{"command": "...", "result": "passed|failed|not_run", "summary": "..."}],
  "review_findings": [],
  "status_after": "succeeded",
  "message": "..."
}
```

## execution/<change-id>/handoffs.json

Use this for tasks that need follow-up, user confirmation, or separate handling.

```json
{
  "schema_version": 2,
  "change_id": "chg-...",
  "updated_at": "ISO-8601",
  "items": [
    {
      "id": "H1",
      "task_id": "T3",
      "type": "user_confirmation|follow_up|blocked|risk|separate_change",
      "status": "open|resolved|deferred",
      "question_or_action": "...",
      "context": "...",
      "recommended_next_step": "..."
    }
  ]
}
```

## execution/<change-id>/final-summary.json

Write this at the end of every apply or resume turn.

```json
{
  "schema_version": 2,
  "change_id": "chg-...",
  "updated_at": "ISO-8601",
  "completed_tasks": ["T1"],
  "incomplete_tasks": ["T2"],
  "blocked_tasks": [],
  "needs_fix": [],
  "needs_review": [],
  "needs_user_confirmation": [],
  "changed_files": ["path/to/file"],
  "tests_run": [{"command": "...", "result": "passed|failed", "summary": "..."}],
  "tests_not_run": [{"command": "...", "reason": "..."}],
  "review_status": "passed|failed|not_run|partial",
  "recommended_next_prompt": "继续执行代码修改",
  "notes": []
}
```

## verification/<change-id>/verification.json

```json
{
  "schema_version": 2,
  "change_id": "chg-...",
  "status": "passed|passed_with_warnings|failed|not_run",
  "completeness": {"status": "passed", "notes": []},
  "correctness": {"status": "passed", "notes": []},
  "coherence": {"status": "passed", "notes": []},
  "commands_run": [{"command": "...", "result": "passed|failed", "summary": "..."}],
  "commands_not_run": [{"command": "...", "reason": "..."}],
  "remaining_risks": []
}
```

## review/<change-id>/review.json

```json
{
  "schema_version": 2,
  "change_id": "chg-...",
  "status": "reviewed",
  "findings": [
    {
      "severity": "low|medium|high|critical",
      "file": "path/to/file",
      "line": null,
      "issue": "...",
      "recommendation": "..."
    }
  ]
}
```

## rollback/<change-id>/rollback.json

```json
{
  "schema_version": 2,
  "change_id": "chg-...",
  "strategy": "git-revert|manual|restore-files|not-needed",
  "files_touched": ["..."],
  "steps": ["..."],
  "risks": ["..."],
  "verified": false
}
```

## archive/<YYYY-MM>/<change-id>.json

```json
{
  "schema_version": 2,
  "change_id": "chg-...",
  "mode": "lite|full",
  "archived_at": "ISO-8601",
  "outcome": "completed|abandoned|superseded",
  "artifacts": ["..."],
  "files_changed": ["..."],
  "verification_summary": "...",
  "rollback_file": ".ai-workflow/rollback/chg-.../rollback.json",
  "baseline_specs_updated": true,
  "notes": []
}
```

## state/current.json

```json
{
  "schema_version": 2,
  "updated_at": "ISO-8601",
  "active_change_id": null,
  "stage": "initialized",
  "next_action": "Clarify the next user request.",
  "blocked": false,
  "blockers": []
}
```

Allowed stages: `initialized`, `exploring`, `grilling`, `prd`, `proposed`, `specified`, `designed`, `planned`, `applying`, `verifying`, `reviewing`, `rollback-ready`, `archived`, `complete`, `blocked`.

## state/progress.jsonl and evidence/<change-id>.jsonl

Example line:

```json
{"ts":"2026-06-19T08:00:00Z","change_id":"chg-...","stage":"planned","message":"Plan created.","files":[".ai-workflow/plans/chg-.../plan.md"]}
```

Evidence lines should be written with `scripts/record_evidence.py` when possible:

```json
{
  "ts": "ISO-8601",
  "evidence_id": "ev-...-kind-random",
  "change_id": "chg-...",
  "task_id": "T1",
  "agent_id": "main",
  "kind": "command|test|review|manual|artifact|risk|rollback|note|status_update",
  "command": "npm test",
  "result": "passed|failed|not_run|partial|unknown|succeeded|needs_fix|needs_review|needs_user_confirmation|blocked|skipped|pending|queued|in_progress",
  "exit_code": 0,
  "duration_ms": 1200,
  "summary": "Unit tests passed.",
  "stdout_summary": "...",
  "stderr_summary": "",
  "files": ["path/to/file"],
  "artifacts": [".ai-workflow/verification/chg-.../verification.json"]
}
```
