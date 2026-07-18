#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

IGNORED_DIRS = {'.ai-workflow','.git','.hg','.svn','.idea','.vscode','__pycache__','node_modules','vendor','dist','build','out','target','.next','.nuxt','.cache','.pytest_cache','.mypy_cache','.ruff_cache','coverage'}
IMPORTANT_FILES = {'package.json','pnpm-lock.yaml','yarn.lock','package-lock.json','bun.lockb','pyproject.toml','requirements.txt','poetry.lock','Pipfile','Cargo.toml','go.mod','pom.xml','build.gradle','settings.gradle','tsconfig.json','vite.config.ts','next.config.js','README.md','AGENTS.md'}
LANG_BY_EXT = {'.ts':'TypeScript','.tsx':'TypeScript','.js':'JavaScript','.jsx':'JavaScript','.py':'Python','.rs':'Rust','.go':'Go','.java':'Java','.kt':'Kotlin','.cs':'C#','.php':'PHP','.rb':'Ruby'}


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')


def rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def run_git(root: Path, args: list[str]) -> str | None:
    try:
        result = subprocess.run(['git', *args], cwd=root, text=True, capture_output=True, timeout=5, check=False)
    except Exception:
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def scan(root: Path) -> dict:
    important_files, config_files = [], []
    source_dirs, test_dirs, doc_dirs = set(), set(), set()
    language_counts = {}
    total_files = 0
    source_files = 0
    for current, dirs, files in os.walk(root):
        current_path = Path(current)
        dirs[:] = [d for d in dirs if d not in IGNORED_DIRS]
        if len(current_path.relative_to(root).parts) > 4:
            dirs[:] = []
            continue
        for dirname in dirs:
            lower = dirname.lower()
            path = rel(current_path / dirname, root)
            if lower in {'src','app','lib','packages'}:
                source_dirs.add(path)
            if lower in {'test','tests','__tests__','spec','e2e'}:
                test_dirs.add(path)
            if lower in {'doc','docs','documentation'}:
                doc_dirs.add(path)
        for filename in files:
            total_files += 1
            path = current_path / filename
            relative = rel(path, root)
            if filename in IMPORTANT_FILES:
                important_files.append(relative)
            if filename.endswith(('.json','.toml','.yaml','.yml','.ini','.config.js','.config.ts')):
                config_files.append(relative)
            language = LANG_BY_EXT.get(path.suffix.lower())
            if language:
                source_files += 1
                language_counts[language] = language_counts.get(language, 0) + 1
    languages = [name for name, _ in sorted(language_counts.items(), key=lambda item: item[1], reverse=True)]
    return {'important_files': sorted(set(important_files)), 'config_files': sorted(set(config_files))[:100], 'source_dirs': sorted(source_dirs), 'test_dirs': sorted(test_dirs), 'doc_dirs': sorted(doc_dirs), 'languages': languages[:8], 'language_counts': language_counts, 'total_files_sampled': total_files, 'source_files_sampled': source_files}


def detect_package_managers(files: list[str]) -> list[str]:
    managers = []
    if 'pnpm-lock.yaml' in files: managers.append('pnpm')
    if 'yarn.lock' in files: managers.append('yarn')
    if 'package-lock.json' in files: managers.append('npm')
    if 'bun.lockb' in files: managers.append('bun')
    if 'package.json' in files and not managers: managers.append('npm')
    if 'pyproject.toml' in files or 'requirements.txt' in files: managers.append('python')
    if 'Cargo.toml' in files: managers.append('cargo')
    if 'go.mod' in files: managers.append('go')
    return managers


def package_json(root: Path) -> dict | None:
    path = root / 'package.json'
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding='utf-8-sig'))
    except Exception:
        return None


def command_inventory(root: Path) -> list[dict]:
    commands = []
    package = package_json(root)
    if package:
        manager = 'pnpm' if (root / 'pnpm-lock.yaml').exists() else 'npm'
        for name, script in sorted((package.get('scripts') or {}).items()):
            commands.append({'name': name, 'command': f'{manager} run {name}', 'source': 'package.json', 'script': script, 'confidence': 'high'})
    if (root / 'pyproject.toml').exists(): commands.append({'name': 'python-test', 'command': 'python -m pytest', 'source': 'pyproject.toml', 'confidence': 'medium'})
    if (root / 'Cargo.toml').exists(): commands.append({'name': 'rust-test', 'command': 'cargo test', 'source': 'Cargo.toml', 'confidence': 'high'})
    if (root / 'go.mod').exists(): commands.append({'name': 'go-test', 'command': 'go test ./...', 'source': 'go.mod', 'confidence': 'high'})
    return commands


def dependency_inventory(root: Path) -> list[dict]:
    package_files = []
    package = package_json(root)
    if package:
        manager = 'pnpm' if (root / 'pnpm-lock.yaml').exists() else 'npm'
        package_files.append({'path': 'package.json', 'manager': manager, 'dependencies': sorted((package.get('dependencies') or {}).keys()), 'dev_dependencies': sorted((package.get('devDependencies') or {}).keys())})
    for path, manager in [('pyproject.toml','python'),('requirements.txt','python'),('Cargo.toml','cargo'),('go.mod','go')]:
        if (root / path).exists():
            package_files.append({'path': path, 'manager': manager, 'dependencies': [], 'dev_dependencies': []})
    return package_files


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding='utf-8-sig'))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def append_jsonl(path: Path, event: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a', encoding='utf-8') as handle:
        handle.write(json.dumps(event, ensure_ascii=False, separators=(',', ':')) + '\n')


def check_skill_dependencies(root: Path, workflow: Path, install_missing: bool) -> dict:
    script = Path(__file__).resolve().parent / 'check_dependencies.py'
    if not script.exists():
        report = {
            'schema_version': 2,
            'checked_at': now(),
            'status': 'skipped',
            'reason': 'scripts/check_dependencies.py is missing.',
        }
        write_json(workflow / 'context' / 'skill-dependencies.json', report)
        return report
    args = [sys.executable, str(script), '--root', str(root)]
    if install_missing:
        args.append('--install-missing-skills')
    else:
        args.append('--no-install-missing-skills')
    try:
        result = subprocess.run(args, text=True, capture_output=True, timeout=60, check=False)
    except Exception as exc:
        report = {
            'schema_version': 2,
            'checked_at': now(),
            'status': 'failed',
            'reason': str(exc),
        }
        write_json(workflow / 'context' / 'skill-dependencies.json', report)
        return report
    try:
        report = json.loads(result.stdout)
    except json.JSONDecodeError:
        report = {
            'schema_version': 2,
            'checked_at': now(),
            'status': 'failed',
            'reason': 'Dependency checker did not return JSON.',
            'stdout_summary': result.stdout[-2000:],
            'stderr_summary': result.stderr[-2000:],
            'exit_code': result.returncode,
        }
    report.setdefault('schema_version', 2)
    report.setdefault('checked_at', now())
    report['exit_code'] = result.returncode
    write_json(workflow / 'context' / 'skill-dependencies.json', report)
    return report


def initialize(root: Path, check_dependencies: bool = True, install_missing_skills: bool = True) -> None:
    root = root.resolve()
    workflow = root / '.ai-workflow'
    try:
        workflow.resolve().relative_to(root)
    except ValueError as exc:
        raise SystemExit('Refusing to initialize workflow outside the project root') from exc
    for directory in [
        'changes',
        'context',
        'specs',
        'state',
        'prds',
        'proposals',
        'requirements',
        'spec-deltas',
        'design',
        'decisions',
        'plans',
        'tasks',
        'execution',
        'review',
        'verification',
        'rollback',
        'archive',
        'evidence',
    ]:
        (workflow / directory).mkdir(parents=True, exist_ok=True)
    scanned = scan(root)
    generated_at = now()
    is_repo = run_git(root, ['rev-parse', '--is-inside-work-tree']) == 'true'
    branch = run_git(root, ['branch', '--show-current']) if is_repo else None
    status = run_git(root, ['status', '--porcelain']) if is_repo else None
    config = workflow / 'config.json'
    config_data = read_json(config) if config.exists() else {}
    rules = config_data.get('rules') if isinstance(config_data.get('rules'), dict) else {}
    rules.update({
        'use_grilling_for_ambiguous_requirements': True,
        'use_grilling_for_high_risk_changes': True,
        'require_plan_before_apply': False,
        'require_plan_before_apply_for_full_lane': True,
        'require_task_board_before_code_changes': True,
        'require_verification_before_complete': True,
        'require_rollback_before_complete': True,
        'forbid_in_progress_tasks_at_turn_end': True,
        'project_local_only': True,
        'prefer_status_update_script': True,
        'prefer_evidence_script': True,
        'prefer_close_change_script': True,
        'prefer_refresh_context_script': True,
        'require_parallel_groups_in_task_board': True,
        'allow_direct_lane_without_artifacts': True,
        'allow_lite_lane_minimal_artifacts': True,
        'require_prd_for_full_lane': True,
        'check_skill_dependencies_on_init': True,
        'install_missing_bundled_skills_on_init': True,
    })
    config_data.update({
        'schema_version': 2,
        'workflow': 'project-workflow',
        'project_root': str(root),
        'workflow_root': str(workflow),
        'markdown_allowed': ['plans/**/plan.md', 'decisions/**/*.md'],
        'rules': rules,
    })
    write_json(config, config_data)
    specs_index = workflow / 'specs' / 'index.json'
    if not specs_index.exists():
        write_json(specs_index, {'schema_version': 2, 'updated_at': generated_at, 'capabilities': []})
    changes_index = workflow / 'changes' / 'index.json'
    if not changes_index.exists():
        write_json(changes_index, {'schema_version': 2, 'updated_at': generated_at, 'active_change_id': None, 'changes': []})
    write_json(workflow / 'context' / 'project.json', {'schema_version': 2, 'generated_at': generated_at, 'root': str(root), 'project_name': root.name, 'git': {'is_repo': is_repo, 'branch': branch or None, 'status': 'dirty' if status else ('clean' if is_repo else 'unknown')}, 'summary': {'description': 'unknown', 'primary_languages': scanned['languages'], 'frameworks': [], 'package_managers': detect_package_managers(scanned['important_files'])}})
    write_json(workflow / 'context' / 'inventory.json', {'schema_version': 2, 'generated_at': generated_at, 'important_files': scanned['important_files'], 'source_dirs': scanned['source_dirs'], 'test_dirs': scanned['test_dirs'], 'doc_dirs': scanned['doc_dirs'], 'config_files': scanned['config_files'], 'ignored_dirs': sorted(IGNORED_DIRS), 'language_counts': scanned['language_counts'], 'total_files_sampled': scanned['total_files_sampled'], 'source_files_sampled': scanned['source_files_sampled']})
    write_json(workflow / 'context' / 'commands.json', {'schema_version': 2, 'generated_at': generated_at, 'commands': command_inventory(root)})
    write_json(workflow / 'context' / 'dependencies.json', {'schema_version': 2, 'generated_at': generated_at, 'package_files': dependency_inventory(root)})
    write_json(workflow / 'context' / 'conventions.json', {'schema_version': 2, 'generated_at': generated_at, 'style': [], 'testing': [], 'architecture': [], 'unknowns': ['No explicit conventions discovered.']})
    dependency_report = check_skill_dependencies(root, workflow, install_missing_skills) if check_dependencies else {'restart_required': False}
    current = workflow / 'state' / 'current.json'
    if not current.exists():
        write_json(current, {'schema_version': 2, 'updated_at': generated_at, 'active_change_id': None, 'stage': 'initialized', 'next_action': 'Explore or propose the next user request.', 'blocked': False, 'blockers': []})
    append_jsonl(workflow / 'state' / 'progress.jsonl', {'ts': generated_at, 'change_id': None, 'stage': 'initialized', 'message': 'Project workflow initialized or refreshed.', 'files': ['.ai-workflow/config.json','.ai-workflow/changes/index.json','.ai-workflow/specs/index.json','.ai-workflow/context/project.json','.ai-workflow/context/inventory.json','.ai-workflow/context/commands.json','.ai-workflow/context/conventions.json','.ai-workflow/context/dependencies.json','.ai-workflow/context/skill-dependencies.json']})
    print(f'Initialized workflow at {workflow}')
    if dependency_report.get('restart_required'):
        installed = ', '.join(dependency_report.get('installed_from_bundle', []))
        print(f'Installed bundled dependency skills: {installed}. Restart Codex to discover them.')


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default='.', help='Project root to initialize')
    parser.add_argument('--skip-dependency-check', action='store_true', help='Do not check project-workflow skill/plugin dependencies')
    parser.add_argument('--no-install-missing-skills', action='store_true', help='Report missing bundled skills without installing them')
    args = parser.parse_args()
    initialize(Path(args.root), check_dependencies=not args.skip_dependency_check, install_missing_skills=not args.no_install_missing_skills)


if __name__ == '__main__':
    main()

