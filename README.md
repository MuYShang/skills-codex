# skills-codex

Personal Codex skills.

## Skills

- `project-workflow`: repo-local AI delivery workflow with direct, lite, and full lanes for requirement clarification, PRD breakdown, planning, bug evidence, task execution, verification, review, archive, and rollback. It includes bundled optional helper skills and checks/installs them during initialization.

Reference catalog:

- [`auth-permission-token-captcha-projects.md`](project-workflow/references/auth-permission-token-captcha-projects.md): GitHub/Gitee projects for permission design, token issuance, IAM/SSO, RBAC, and human verification.

## Install

Install with Codex's skill installer:

```bash
python ~/.codex/skills/.system/skill-installer/scripts/install-skill-from-github.py --repo MuYShang/skills-codex --path project-workflow
```

On Windows, if your Codex home is under your user profile:

```powershell
python "$env:USERPROFILE\.codex\skills\.system\skill-installer\scripts\install-skill-from-github.py" --repo MuYShang/skills-codex --path project-workflow
```

Restart Codex after installing so the new skill is discovered.
