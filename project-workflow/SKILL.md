---
name: project-workflow
description: Initialize and operate a repo-local AI workflow system with direct, lite, and full lanes for project understanding, requirement clarification, PRD breakdown, proposal/spec/design planning, evidence-first bug diagnosis and fixes, task execution, parallel coding-agent coordination, code review, testing, verification, archive, and rollback. Use when the user wants a vibe-init or OpenSpec-style workflow, asks to initialize project context for AI, wants lightweight handling for small bugs or investigations, wants full PRD-to-delivery planning, wants to diagnose or fix bugs with reproduction and root cause evidence, wants to stress-test or grill requirements before building, says to start code changes or begin implementation, wants plan/task/review/rollback files, or asks to maintain AI-readable project state across coding sessions.
---

# Project Workflow

Use this skill to create and maintain a repo-local `.ai-workflow/` workspace. It borrows the strongest OpenSpec ideas, but keeps this workflow JSON-first: durable project context, PRDs, change proposals, spec deltas, design records, tasks, execution state, verification, review, archive, and rollback are machine-readable by default.

The workflow is project-local. Initialization must only create or update files under the current project's `.ai-workflow/` directory. Never place workflow state in the global skill directory, the user's home directory, another repository, or a shared cross-project location.

Human-facing Markdown is limited to:
- `plans/<change-id>/plan.md`
- `decisions/<change-id>/*.md`

All other workflow artifacts must be JSON or JSONL unless the user explicitly asks otherwise.

## Core Model

Treat the workflow as actions, not rigid phases. Planning, implementation, verification, and refinement can loop as the codebase teaches you more.

Still enforce these safety gates:

- Do not implement before there is either a user-approved emergency edit or enough artifacts for the selected lane to define intent, scope, tasks, and verification.
- Do not complete before review, verification, and rollback/archive records exist.
- When implementation invalidates the plan or design, update the artifacts instead of pretending the original plan is still true.
- Do not leave tasks in `in_progress` at the end of a work turn; convert them to `succeeded`, `needs_fix`, `needs_review`, `needs_user_confirmation`, or `blocked`.
- For bug fixes, enforce the Bug Evidence Gate before editing code unless the user explicitly approves an emergency edit.

## Flow Lanes

Choose the lightest lane that preserves correctness. Upgrade lanes when codebase evidence shows the work is riskier than expected.

### Direct Lane

Use for read-only questions, command output, repository lookup, explanations, small investigations, or "where is this?" tasks.

- Do not create `.ai-workflow/` artifacts.
- Do not edit code.
- If the answer reveals a needed code change, upgrade to lite or full before editing.

### Lite Lane

Use for small, low-risk changes and focused bug fixes:

- touches 1-3 files
- no public API, schema, permission, security, migration, dependency, or cross-module contract change
- acceptance criteria are obvious or can be stated in a few bullets
- verification can be narrow and concrete

Lite artifacts:

- `requirements/<change-id>/clarification.json`: goal, scope, acceptance criteria, constraints, risks
- `tasks/<change-id>/tasks.json`: 1-3 executable tasks with files and verification
- `execution/<change-id>/task-board.json`: required before code edits
- `evidence/<change-id>.jsonl`: commands, reproduction, tests, manual checks, review notes
- `execution/<change-id>/final-summary.json`, `verification`, `review`, `rollback`, and `archive` before completion

Lite skips PRD/spec/design/proposal by default. Add any skipped artifact when the work becomes ambiguous, broad, behavior-changing, or expensive to undo.

### Full Lane

Use for product work, PRD requests, new features, behavior changes, broad refactors, architecture/data/security/performance work, migrations, multi-agent execution, or anything hard to undo.

Full artifacts:

- PRD: user problem, goals, personas, user stories, scope, non-goals, acceptance criteria, metrics, risks
- Proposal: why the change exists, what changes, affected capabilities, impact, non-goals
- Specs or spec deltas: testable behavior in Given/When/Then form
- Design: architecture, alternatives, decisions, risks, migration, open questions
- Plan and tasks: exact implementation sequence, files, verification, rollback
- Execution board, evidence, verification, review, rollback, and archive

## Bug Evidence Gate

Use this gate whenever the user asks to diagnose or fix a bug, regression, crash, failing test, broken behavior, or unexpected output.

Before changing production code:

- identify the likely affected code paths, files, functions, APIs, or state transitions
- reproduce the issue with the smallest reliable steps available
- add or identify a failing test, command, log, screenshot, trace, or manual reproduction record that proves the bug exists
- run the failing test or reproduction before the fix and record the failure as evidence
- explain the root cause and point to the exact file/function/module responsible
- only then start the code change

If the bug cannot be reproduced reliably:

- do not make speculative code changes
- state what information is missing
- ask for the smallest missing detail needed to reproduce
- optionally add diagnostic logging or a targeted probe only when it is low risk and reversible

After the fix:

- rerun the original failing test or reproduction
- run relevant neighboring regression tests when available
- record before/after results in `.ai-workflow/evidence/<change-id>.jsonl`
- include the root cause, changed files, verification commands, and regression risk in the final summary

The durable model is:

```text
project context   = what this repo looks like now
flow lane         = direct, lite, or full
PRD               = product intent and acceptance criteria when full planning is needed
baseline specs    = current intended behavior, grouped by capability
change            = one proposed piece of work
spec delta        = how this change modifies intended behavior
tasks             = executable work items
execution board   = task status, agent assignment, test/review loops
verification      = completeness + correctness + coherence checks
archive           = final record after a completed change
```

## Quick Start

1. Inspect the project root and determine whether `.ai-workflow/` exists.
2. If missing or stale, run:

```bash
python <skill-dir>/scripts/init_project_workflow.py --root <project-root>
```

Initialization also checks project-workflow's optional skill/plugin dependencies. It installs missing bundled skills from `dependencies/bundled-skills/` into `$CODEX_HOME/skills` and writes `.ai-workflow/context/skill-dependencies.json`. Restart Codex if new skills were installed. Plugins are reported but must be installed or connected through Codex.

3. If `.ai-workflow/` already exists from an older version, refresh it in place:

```bash
python <skill-dir>/scripts/migrate_workflow.py --root <project-root>
```

4. Read `.ai-workflow/context/project.json`, `.ai-workflow/context/inventory.json`, and `.ai-workflow/state/current.json`.
5. Choose direct, lite, or full. Direct does not need artifacts.
6. For a new lite/full request, create a change id: `chg-YYYYMMDD-HHMMSS-short-slug`.
7. Prefer creating the change scaffold with:

```bash
python <skill-dir>/scripts/new_change.py --root <project-root> --mode lite --title "<short title>" --request "<user request>"
python <skill-dir>/scripts/new_change.py --root <project-root> --mode full --title "<short title>" --request "<user request>"
```

8. If a lite change becomes ambiguous, broad, behavior-changing, cross-module, or expensive to undo, upgrade it:

```bash
python <skill-dir>/scripts/upgrade_change.py --root <project-root> --change-id <change-id>
```

9. Start with `explore` when the request is unclear; use `propose` when the intent is clear enough.
10. Run the validator before resuming or completing substantive work:

```bash
python <skill-dir>/scripts/validate_workflow.py --root <project-root>
```

Refresh project context whenever dependencies, scripts, directories, or framework signals change:

```bash
python <skill-dir>/scripts/refresh_context.py --root <project-root>
```

## Directory Contract

Create and maintain this structure:

```text
.ai-workflow/
  config.json
  changes/
    index.json
  context/
    project.json
    inventory.json
    commands.json
    conventions.json
    dependencies.json
    skill-dependencies.json
  specs/
    index.json
    <capability>.json
  state/
    current.json
    progress.jsonl
  prds/<change-id>/prd.json
  proposals/<change-id>/proposal.json
  requirements/<change-id>/
    clarification.json
    grilling.jsonl
  spec-deltas/<change-id>/<capability>.json
  design/<change-id>/design.json
  decisions/<change-id>/decision.md
  plans/<change-id>/plan.md
  tasks/<change-id>/tasks.json
  execution/<change-id>/
    task-board.json
    agent-runs.jsonl
    handoffs.json
    final-summary.json
  review/<change-id>/review.json
  verification/<change-id>/verification.json
  rollback/<change-id>/rollback.json
  archive/<YYYY-MM>/<change-id>.json
  evidence/<change-id>.jsonl
```

Do not create Markdown outside `plans/` and `decisions/`.

## Actions

### Direct Answer

Use when the user only needs a read-only answer, a short investigation, repository orientation, command output, or a small explanation.

Inspect enough context to answer accurately. Do not create workflow artifacts. If the work turns into implementation, choose lite or full and create a change scaffold before editing.

### Explore

Use when the user has a fuzzy idea, a bug with unknown cause, a broad refactor, performance work, or multiple possible approaches.

Ask focused questions and inspect the repo enough to identify intent, current behavior, affected capabilities, likely scope, non-goals, acceptance criteria, verification expectations, and rollback needs.

Write `requirements/<change-id>/clarification.json`. If the user is still exploring, keep `state/current.json.stage` as `exploring`.

### New Change Scaffold

Use `scripts/new_change.py` when starting a new lite/full requirement or when the user asks to begin a new change. It creates the project-local change directories, lane-aware placeholder JSON artifacts, optional `plan.md`, empty execution logs, and updates `.ai-workflow/changes/index.json`.

Examples:

```bash
python <skill-dir>/scripts/new_change.py --root <project-root> --mode lite --title "fix login redirect" --request "<original request>"
python <skill-dir>/scripts/new_change.py --root <project-root> --mode full --title "add login rate limit" --request "<original request>"
python <skill-dir>/scripts/new_change.py --root <project-root> --mode full --title "risky refactor" --request "<original request>" --grilling true
```

Use `--grilling true` when the requirement should immediately enter the grilling flow.

### Upgrade Lane

Use `scripts/upgrade_change.py` when lite work turns into full work after codebase inspection, bug evidence, user feedback, or review.

Upgrade instead of continuing in lite when the change becomes ambiguous, broad, behavior-changing, cross-module, security/data/API-related, migration-related, dependent on external services, or expensive to undo.

```bash
python <skill-dir>/scripts/upgrade_change.py --root <project-root> --change-id <change-id>
```

The upgrade creates missing PRD, proposal, design, plan, spec-delta, and runtime directories; updates lane fields from `lite` to `full`; preserves existing clarification, tasks, evidence, and task-board execution status; and moves the active stage to `prd` unless `--no-activate` is used.

After upgrading, complete the PRD and proposal before continuing. Update tasks and regenerate or review the task board if the task shape changed.

### Migrate Workflow

Use `scripts/migrate_workflow.py` when `.ai-workflow/` already exists, when the skill has been upgraded, or when validation reports missing runtime files.

```bash
python <skill-dir>/scripts/migrate_workflow.py --root <project-root>
python <skill-dir>/scripts/migrate_workflow.py --root <project-root> --create-missing-task-boards
```

The migration must only touch the current project's `.ai-workflow/`. It updates config rules, creates missing workflow directories, restores missing index/state/spec files, ensures per-change execution logs and handoff files exist, and can create missing task boards from `tasks.json` when explicitly requested.

### Refresh Context

Use `scripts/refresh_context.py` after dependency changes, script changes, major directory changes, framework changes, or before planning in a stale project.

```bash
python <skill-dir>/scripts/refresh_context.py --root <project-root>
```

It updates only `.ai-workflow/context/*.json` and appends a progress event. It must not change active requirements, plans, task status, reviews, verification, rollback, or archive records.

### Dependency Check

Use `scripts/check_dependencies.py` when a user asks whether the related project-workflow skills or plugins are available, or after installing this skill from GitHub.

```bash
python <skill-dir>/scripts/check_dependencies.py --root <project-root> --install-missing-skills
```

The dependency manifest lives at `references/dependencies.json`. Bundled skills live under `dependencies/bundled-skills/` with `SKILL.bundle.md` files so they are not accidentally discovered before installation. The checker restores those files to `SKILL.md` when copying them to `$CODEX_HOME/skills/<skill-name>`.

Bundled optional skills include `grill-me`, `grilling`, `diagnosing-bugs`, `tdd`, `handoff`, `implement`, `to-prd`, and `to-issues`. They enhance this workflow but are not required for the core direct/lite/full lanes.

Plugin dependencies such as GitHub and multi-agent tools are reported only. Do not claim they were installed by the script; connector installation and account authorization must happen in Codex.

### Grill Requirements

Use this action during requirement confirmation when any of these apply:

- the user asks to `grill` the idea, plan, or requirements
- the requirement is vague, broad, high-risk, cross-module, or expensive to undo
- acceptance criteria, edge cases, non-goals, or rollback expectations are unclear
- important decisions depend on user preference rather than code facts

Follow the `grilling` style:

- ask exactly one question at a time
- include your recommended answer with each question
- wait for the user's answer before asking the next question
- if a question can be answered by reading the codebase, inspect the code instead of asking
- walk down one branch of the design or product decision tree at a time
- stop when intent, scope, non-goals, acceptance criteria, constraints, risks, and next decisions are clear enough to write artifacts

Append each exchange to `requirements/<change-id>/grilling.jsonl`:

```json
{"ts":"ISO-8601","question":"...","recommended_answer":"...","user_answer":"...","resolved":true,"source":"user|codebase|inference","writes_to":["acceptance_criteria"]}
```

Then update `requirements/<change-id>/clarification.json` with `grilling_used`, `grilling_summary`, and the clarified answers. If a choice affects architecture, product behavior, scope, or rollback, also write or update `decisions/<change-id>/decision.md`.

While this action is active, set `state/current.json.stage` to `grilling`.

### PRD

Use this action in the full lane, or when the user explicitly asks for PRD/product breakdown.

Write `prds/<change-id>/prd.json` with problem, goals, users or personas, user stories, scope, non-goals, acceptance criteria, metrics or success signals, constraints, risks, dependencies, and open questions.

Keep PRD content product-facing. Technical implementation belongs in proposal, design, plan, or tasks.

### Propose

Create `proposals/<change-id>/proposal.json` once intent is clear enough.

The proposal must answer: why this change exists, what will change, new/modified/removed capabilities, affected code/APIs/data/dependencies/users, and explicit non-goals.

Keep proposal content concise and factual. Implementation details belong in `design.json` or `tasks.json`.

### Specify

Create or update JSON specs when behavior changes.

- Baseline specs in `.ai-workflow/specs/*.json` describe current intended behavior.
- Spec deltas in `.ai-workflow/spec-deltas/<change-id>/*.json` describe ADDED, MODIFIED, REMOVED, or RENAMED behavior.
- Each requirement must have at least one testable scenario.
- Prefer Given/When/Then fields in JSON.

If the change only adjusts internal implementation without changing intended behavior, record `"spec_delta_required": false` in the proposal.

### Design

Create `design/<change-id>/design.json` when multiple modules/services are affected, architecture/data/security/performance/migration/external dependencies are involved, or there are meaningful alternatives to choose between.

If a human-readable decision is needed, write `decisions/<change-id>/decision.md`. Keep decisions short: Context, Options, Decision, Consequences.

### Plan

Write `plans/<change-id>/plan.md` before full-lane implementation. This is human-readable and should include objective, current understanding, affected capabilities, files likely to change, implementation sequence, verification plan, rollback summary, and open questions.

For lite lane, `plan.md` is optional. Prefer a concise `tasks.json` with exact files, steps, verification, and rollback. Create `plan.md` only when the small change needs human-readable reasoning.

Then write `tasks/<change-id>/tasks.json` as the machine-readable source of truth.

Each task should produce an independently testable deliverable and include a risk level:

- `low`: may run in parallel when files do not overlap
- `medium`: may run in parallel only after checking dependencies and files
- `high`: run sequentially under the main agent
- `critical`: ask the user before execution

For behavior changes and bug fixes, prefer RED/GREEN/REFACTOR task steps: prove the behavior or bug first, implement the smallest fix, rerun the target check, then run neighboring regression checks.

### Apply

Trigger this action when the user says phrases like "start coding", "start implementation", "apply", "implement", "begin the change", or the Chinese equivalents for starting code changes.

Implement by working through `tasks.json` and maintaining `execution/<change-id>/task-board.json` as the live source of truth.

Before editing code:

- load the selected lane's required artifacts: lite loads clarification/tasks/evidence; full loads PRD/proposal/spec/design/plan/tasks when present
- satisfy the Bug Evidence Gate first when the task is a bug fix
- create or refresh `execution/<change-id>/task-board.json` with `scripts/new_task_board.py`
- validate the workflow with `scripts/validate_workflow.py`
- mark selected tasks as `queued` or `in_progress` with `scripts/update_change_status.py` before any agent starts work
- execute tasks by `parallel_plan` groups; tasks in the same group may run together only when they do not touch the same planned files and do not depend on each other

Parallelize only when tasks have low conflict risk:

- safe: independent files, independent modules, no shared migrations, no shared public API edits
- unsafe: same files, shared data model, cross-cutting architecture, generated files, lockfiles, migrations, global config
- never parallelize `high` or `critical` risk tasks
- `new_task_board.py` assigns `parallel_group`, `planned_files`, and `parallel_plan`; follow those groups unless new code evidence makes them unsafe

Claim and release task ownership:

- before editing, set task status to `in_progress`, set `assigned_agent`, `files_claimed`, `claim_token`, and `started_at`
- prefer `scripts/update_change_status.py` for task status changes so `task-board.json`, `tasks.json`, `changes/index.json`, `state/current.json`, `agent-runs.jsonl`, and evidence stay aligned
- do not claim a task if another active task has overlapping `files_claimed`
- after work, release the claim by setting a terminal or waiting status and `completed_at`
- if the turn ends before completion, set `blocked`, `needs_fix`, `needs_review`, or `needs_user_confirmation`; do not leave `in_progress`

When multi-agent tools are available, dispatch one agent per independent task batch. Each agent must:

1. claim tasks in `task-board.json`
2. implement only its assigned task scope
3. run task-specific tests or checks
4. perform a self-review
5. record modified files, test results, review findings, and follow-up status
6. mark the task result as `succeeded`, `needs_fix`, `needs_review`, `needs_user_confirmation`, or `blocked`

If multi-agent tools are unavailable or parallelism is unsafe, execute tasks sequentially using the same records.

During implementation:
- read relevant context, proposal, spec delta, design, and task files first
- update task statuses with `scripts/update_change_status.py` as work proceeds
- record command/test/review evidence with `scripts/record_evidence.py`
- append agent/task execution events to `execution/<change-id>/agent-runs.jsonl`
- append progress to `state/progress.jsonl`
- update `execution/<change-id>/handoffs.json` with tasks that require user confirmation, later cleanup, or separate follow-up changes
- if learning changes the plan, update proposal/spec/design/tasks before continuing

After every task:

- run the narrowest meaningful verification first, then broader checks when risk warrants
- review the diff for that task
- if tests or review fail, mark `needs_fix`, fix, retest, and review again
- if the task cannot be completed safely, mark `blocked` or `needs_user_confirmation` and record why
- never leave a task `in_progress` after the active work turn ends

Status update examples:

```bash
python <skill-dir>/scripts/update_change_status.py --root <project-root> --change-id <change-id> --stage applying
python <skill-dir>/scripts/update_change_status.py --root <project-root> --change-id <change-id> --task-id T1 --task-status in_progress --agent-id main --files-claimed src/app.ts
python <skill-dir>/scripts/update_change_status.py --root <project-root> --change-id <change-id> --task-id T1 --task-status succeeded --files-changed src/app.ts --test "npm test::passed::unit tests passed" --review-result passed
python <skill-dir>/scripts/update_change_status.py --root <project-root> --change-id <change-id> --task-id T2 --task-status needs_user_confirmation --handoff-question "Confirm whether to add a migration?"
```

Evidence examples:

```bash
python <skill-dir>/scripts/record_evidence.py --root <project-root> --change-id <change-id> --task-id T1 --kind test --command "npm test" --exit-code 0 --summary "Unit tests passed." --attach-to-task-as test
python <skill-dir>/scripts/record_evidence.py --root <project-root> --change-id <change-id> --kind review --result passed --summary "Diff reviewed; no blocking findings."
```

### Resume

Use when the user says "continue", "resume", "continue code execution", or returns after an interrupted apply flow.

To resume:

1. Read `state/current.json` to identify the active change. If absent, choose the latest change with an execution board and ask only if ambiguous.
2. Read `execution/<change-id>/task-board.json`, `execution/<change-id>/handoffs.json`, and `tasks/<change-id>/tasks.json`.
3. Run `scripts/validate_workflow.py --root <project-root> --change-id <change-id>`.
4. Continue in this order:
   - resolve `needs_user_confirmation` by asking the user
   - fix `needs_fix`
   - review `needs_review`
   - retry or unblock `blocked` only when safe
   - execute remaining `pending` tasks
5. Update `final-summary.json` at the end of the turn.

### Summarize Execution

At the end of every apply/resume turn, write `execution/<change-id>/final-summary.json` with completed tasks, active or blocked tasks, changed files, tests run, tests not run, review status, user confirmations needed, and recommended next prompt.

Prefer generating it with:

```bash
python <skill-dir>/scripts/write_final_summary.py --root <project-root> --change-id <change-id>
```

### Verify

Write `verification/<change-id>/verification.json` before final response. Verify across three dimensions:

- `completeness`: tasks complete, acceptance criteria covered, planned files handled
- `correctness`: implementation matches proposal and spec scenarios
- `coherence`: code structure matches design, naming, conventions, and rollback plan

Document commands run, results, commands not run, and remaining risks.

Prefer closing with `scripts/close_change.py` once apply/resume work is done. It derives `final-summary.json`, `verification.json`, `review.json`, `rollback.json`, and `archive/<YYYY-MM>/<change-id>.json` from the execution board and evidence.

### Review

Write `review/<change-id>/review.json` after verification or when requested. Findings should be ordered by severity. Blocking findings return the workflow to `apply`.

### Rollback

Write `rollback/<change-id>/rollback.json` with strategy, files touched, recovery steps, risks, and verification status.

Never execute destructive rollback commands unless the user explicitly approves them.

### Archive

When a change is complete, write `archive/<YYYY-MM>/<change-id>.json`.

Archive records must include final outcome, artifacts produced, files changed, verification summary, rollback pointer, and whether baseline specs were updated.

If spec deltas represent new intended behavior, merge the accepted behavior into `.ai-workflow/specs/*.json` before archive, or record why not.

Prefer:

```bash
python <skill-dir>/scripts/close_change.py --root <project-root> --change-id <change-id> --baseline-specs-updated true
```

`close_change.py` must refuse completed archives when tasks are incomplete, verification fails, or the task board is missing, unless `--force` is used for an intentional abandoned or superseded closure.

## Continue vs New Change

Update the existing change when the intent is the same, scope is narrowing, implementation reveals small corrections, or more than half the original plan still applies.

Start a new change when the user is solving a different problem, scope has expanded enough to make the original proposal misleading, or the original change can be completed independently.

## Stage Values

Use these stage values in `state/current.json`:

`initialized`, `exploring`, `grilling`, `prd`, `proposed`, `specified`, `designed`, `planned`, `applying`, `verifying`, `reviewing`, `rollback-ready`, `archived`, `complete`, `blocked`.

## Reference Files

Read `references/workflow-schema.md` when creating or validating artifacts.

Read `references/auth-permission-token-captcha-projects.md` when the user asks for references, architecture choices, or project comparisons around permission design, RBAC, token issuance, IAM/SSO, OAuth2/OIDC, API keys, CAPTCHA, behavior verification, or anti-abuse gates.

## Schema Reference

`references/workflow-schema.md` is the machine-readable workflow artifact schema guide.
