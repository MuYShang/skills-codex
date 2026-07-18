#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


IGNORED_DIRS = {
    ".ai-workflow",
    ".git",
    ".hg",
    ".svn",
    ".idea",
    ".vscode",
    "__pycache__",
    "node_modules",
    "vendor",
    "dist",
    "build",
    "out",
    "target",
    ".next",
    ".nuxt",
    ".cache",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "coverage",
}

IMPORTANT_FILES = {
    "package.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "package-lock.json",
    "bun.lockb",
    "pyproject.toml",
    "requirements.txt",
    "poetry.lock",
    "Pipfile",
    "Cargo.toml",
    "go.mod",
    "pom.xml",
    "build.gradle",
    "settings.gradle",
    "tsconfig.json",
    "vite.config.ts",
    "next.config.js",
    "README.md",
    "AGENTS.md",
}

LANG_BY_EXT = {
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".py": "Python",
    ".rs": "Rust",
    ".go": "Go",
    ".java": "Java",
    ".kt": "Kotlin",
    ".cs": "C#",
    ".php": "PHP",
    ".rb": "Ruby",
}


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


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


def run_git(root: Path, args: list[str]) -> str | None:
    try:
        result = subprocess.run(["git", *args], cwd=root, text=True, capture_output=True, timeout=5, check=False)
    except Exception:
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def ensure_workflow(root: Path) -> Path:
    root = root.resolve()
    workflow = root / ".ai-workflow"
    if not workflow.exists():
        raise SystemExit("Missing .ai-workflow. Run init_project_workflow.py first.")
    try:
        workflow.resolve().relative_to(root)
    except ValueError as exc:
        raise SystemExit("Refusing to refresh workflow files outside the project root.") from exc
    return workflow


def scan(root: Path) -> dict[str, Any]:
    important_files, config_files = [], []
    source_dirs, test_dirs, doc_dirs = set(), set(), set()
    language_counts: dict[str, int] = {}
    total_files = 0
    scanned_files = 0

    for current, dirs, files in os.walk(root):
        current_path = Path(current)
        dirs[:] = [dirname for dirname in dirs if dirname not in IGNORED_DIRS]
        if len(current_path.relative_to(root).parts) > 4:
            dirs[:] = []
            continue
        for dirname in dirs:
            lower = dirname.lower()
            path = rel(current_path / dirname, root)
            if lower in {"src", "app", "lib", "packages"}:
                source_dirs.add(path)
            if lower in {"test", "tests", "__tests__", "spec", "e2e"}:
                test_dirs.add(path)
            if lower in {"doc", "docs", "documentation"}:
                doc_dirs.add(path)
        for filename in files:
            total_files += 1
            path = current_path / filename
            relative = rel(path, root)
            if filename in IMPORTANT_FILES:
                important_files.append(relative)
            if filename.endswith((".json", ".toml", ".yaml", ".yml", ".ini", ".config.js", ".config.ts")):
                config_files.append(relative)
            language = LANG_BY_EXT.get(path.suffix.lower())
            if language:
                scanned_files += 1
                language_counts[language] = language_counts.get(language, 0) + 1

    languages = [name for name, _ in sorted(language_counts.items(), key=lambda item: item[1], reverse=True)]
    return {
        "important_files": sorted(set(important_files)),
        "config_files": sorted(set(config_files))[:100],
        "source_dirs": sorted(source_dirs),
        "test_dirs": sorted(test_dirs),
        "doc_dirs": sorted(doc_dirs),
        "languages": languages[:8],
        "language_counts": language_counts,
        "total_files_sampled": total_files,
        "source_files_sampled": scanned_files,
    }


def detect_package_managers(files: list[str]) -> list[str]:
    managers = []
    if "pnpm-lock.yaml" in files:
        managers.append("pnpm")
    if "yarn.lock" in files:
        managers.append("yarn")
    if "package-lock.json" in files:
        managers.append("npm")
    if "bun.lockb" in files:
        managers.append("bun")
    if "package.json" in files and not managers:
        managers.append("npm")
    if "pyproject.toml" in files or "requirements.txt" in files:
        managers.append("python")
    if "Cargo.toml" in files:
        managers.append("cargo")
    if "go.mod" in files:
        managers.append("go")
    return managers


def package_json(root: Path) -> dict[str, Any] | None:
    path = root / "package.json"
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def detect_frameworks(package: dict[str, Any] | None) -> list[str]:
    if not package:
        return []
    dependencies = set((package.get("dependencies") or {}).keys()) | set((package.get("devDependencies") or {}).keys())
    known = {
        "next": "Next.js",
        "react": "React",
        "vue": "Vue",
        "svelte": "Svelte",
        "vite": "Vite",
        "express": "Express",
        "fastify": "Fastify",
        "nestjs": "NestJS",
        "jest": "Jest",
        "vitest": "Vitest",
        "playwright": "Playwright",
        "cypress": "Cypress",
    }
    return [label for dependency, label in known.items() if dependency in dependencies]


def command_inventory(root: Path) -> list[dict[str, Any]]:
    commands: list[dict[str, Any]] = []
    package = package_json(root)
    if package:
        manager = "pnpm" if (root / "pnpm-lock.yaml").exists() else ("yarn" if (root / "yarn.lock").exists() else "npm")
        for name, script in sorted((package.get("scripts") or {}).items()):
            commands.append({"name": name, "command": f"{manager} run {name}", "source": "package.json", "script": script, "confidence": "high"})
    if (root / "pyproject.toml").exists():
        commands.append({"name": "python-test", "command": "python -m pytest", "source": "pyproject.toml", "confidence": "medium"})
    if (root / "Cargo.toml").exists():
        commands.append({"name": "rust-test", "command": "cargo test", "source": "Cargo.toml", "confidence": "high"})
    if (root / "go.mod").exists():
        commands.append({"name": "go-test", "command": "go test ./...", "source": "go.mod", "confidence": "high"})
    return commands


def dependency_inventory(root: Path) -> list[dict[str, Any]]:
    package_files: list[dict[str, Any]] = []
    package = package_json(root)
    if package:
        manager = "pnpm" if (root / "pnpm-lock.yaml").exists() else ("yarn" if (root / "yarn.lock").exists() else "npm")
        package_files.append(
            {
                "path": "package.json",
                "manager": manager,
                "dependencies": sorted((package.get("dependencies") or {}).keys()),
                "dev_dependencies": sorted((package.get("devDependencies") or {}).keys()),
            }
        )
    for path, manager in [("pyproject.toml", "python"), ("requirements.txt", "python"), ("Cargo.toml", "cargo"), ("go.mod", "go")]:
        if (root / path).exists():
            package_files.append({"path": path, "manager": manager, "dependencies": [], "dev_dependencies": []})
    return package_files


def refresh(root: Path) -> dict[str, Any]:
    root = root.resolve()
    workflow = ensure_workflow(root)
    generated_at = now()
    scanned = scan(root)
    package = package_json(root)
    is_repo = run_git(root, ["rev-parse", "--is-inside-work-tree"]) == "true"
    branch = run_git(root, ["branch", "--show-current"]) if is_repo else None
    status = run_git(root, ["status", "--porcelain"]) if is_repo else None

    files_written = [
        ".ai-workflow/context/project.json",
        ".ai-workflow/context/inventory.json",
        ".ai-workflow/context/commands.json",
        ".ai-workflow/context/conventions.json",
        ".ai-workflow/context/dependencies.json",
    ]
    write_json(
        workflow / "context" / "project.json",
        {
            "schema_version": 2,
            "generated_at": generated_at,
            "root": str(root),
            "project_name": root.name,
            "git": {"is_repo": is_repo, "branch": branch or None, "status": "dirty" if status else ("clean" if is_repo else "unknown")},
            "summary": {
                "description": "unknown",
                "primary_languages": scanned["languages"],
                "frameworks": detect_frameworks(package),
                "package_managers": detect_package_managers(scanned["important_files"]),
            },
        },
    )
    write_json(
        workflow / "context" / "inventory.json",
        {
            "schema_version": 2,
            "generated_at": generated_at,
            "important_files": scanned["important_files"],
            "source_dirs": scanned["source_dirs"],
            "test_dirs": scanned["test_dirs"],
            "doc_dirs": scanned["doc_dirs"],
            "config_files": scanned["config_files"],
            "ignored_dirs": sorted(IGNORED_DIRS),
            "language_counts": scanned["language_counts"],
            "total_files_sampled": scanned["total_files_sampled"],
            "source_files_sampled": scanned["source_files_sampled"],
        },
    )
    write_json(workflow / "context" / "commands.json", {"schema_version": 2, "generated_at": generated_at, "commands": command_inventory(root)})
    write_json(workflow / "context" / "dependencies.json", {"schema_version": 2, "generated_at": generated_at, "package_files": dependency_inventory(root)})
    existing_conventions = read_json(workflow / "context" / "conventions.json", {})
    write_json(
        workflow / "context" / "conventions.json",
        {
            "schema_version": 2,
            "generated_at": generated_at,
            "style": existing_conventions.get("style", []) if isinstance(existing_conventions, dict) else [],
            "testing": existing_conventions.get("testing", []) if isinstance(existing_conventions, dict) else [],
            "architecture": existing_conventions.get("architecture", []) if isinstance(existing_conventions, dict) else [],
            "unknowns": existing_conventions.get("unknowns", ["No explicit conventions discovered."]) if isinstance(existing_conventions, dict) else ["No explicit conventions discovered."],
        },
    )
    append_jsonl(workflow / "state" / "progress.jsonl", {"ts": generated_at, "change_id": None, "stage": "context-refreshed", "message": "Project context refreshed.", "files": files_written})
    return {"ok": True, "workflow": str(workflow), "generated_at": generated_at, "files": files_written, "languages": scanned["languages"], "commands": len(command_inventory(root))}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".", help="Project root containing .ai-workflow")
    args = parser.parse_args()
    print(json.dumps(refresh(Path(args.root)), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
