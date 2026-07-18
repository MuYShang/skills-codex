#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import shutil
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


def skill_dir() -> Path:
    return Path(__file__).resolve().parents[1]


def codex_home() -> Path:
    value = os.environ.get("CODEX_HOME")
    if value:
        return Path(value).expanduser().resolve()
    return (Path.home() / ".codex").resolve()


def parse_frontmatter_name(path: Path) -> str | None:
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return None
    if not lines or lines[0].strip() != "---":
        return None
    for line in lines[1:80]:
        if line.strip() == "---":
            break
        if line.startswith("name:"):
            return line.split(":", 1)[1].strip().strip("'\"")
    return None


def discover_installed_skills(skills_root: Path) -> dict[str, Path]:
    found: dict[str, Path] = {}
    if not skills_root.exists():
        return found
    for path in skills_root.rglob("SKILL.md"):
        parts = {part.lower() for part in path.parts}
        if "bundled-skills" in parts or "dependencies" in parts:
            continue
        name = parse_frontmatter_name(path)
        if name and name not in found:
            found[name] = path.parent
    return found


def copy_bundled_skill(source: Path, destination: Path, force: bool) -> str:
    source = source.resolve()
    root = skill_dir().resolve()
    try:
        source.relative_to(root)
    except ValueError as exc:
        raise SystemExit(f"Refusing to install bundled skill outside project-workflow: {source}") from exc
    if not source.exists():
        return "missing_bundle"
    if destination.exists():
        if not force:
            return "already_exists"
        shutil.rmtree(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, destination, ignore=shutil.ignore_patterns("__pycache__"))
    bundle_file = destination / "SKILL.bundle.md"
    skill_file = destination / "SKILL.md"
    if bundle_file.exists():
        bundle_file.replace(skill_file)
    if not skill_file.exists():
        return "invalid_bundle"
    return "installed"


def plugin_status(plugin: dict[str, Any], home: Path) -> tuple[str, str | None]:
    plugin_id = str(plugin.get("id") or plugin.get("name") or "").lower()
    cache = home / "plugins" / "cache"
    if plugin_id == "multi-agent-tools":
        return "unknown", "Runtime tool availability is session-specific; check Codex tool list when work starts."
    if not cache.exists():
        return "missing", "No Codex plugin cache directory found."
    if "github" in plugin_id:
        matches = list(cache.rglob("skills/github/SKILL.md")) + list(cache.rglob("skills/yeet/SKILL.md"))
        if matches:
            return "installed_or_cached", "GitHub plugin files are present; account connection may still be required."
        return "missing", "Install and connect the GitHub plugin in Codex when GitHub workflows are needed."
    return "unknown", "Plugin detection is not available for this plugin id."


def check_dependencies(root: Path | None, install_missing: bool, force_install: bool) -> dict[str, Any]:
    current_skill = skill_dir()
    manifest = read_json(current_skill / "references" / "dependencies.json", {"schema_version": 2, "skills": [], "plugins": []})
    home = codex_home()
    skills_root = home / "skills"
    installed = discover_installed_skills(skills_root)

    skill_results: list[dict[str, Any]] = []
    missing_optional: list[str] = []
    missing_required: list[str] = []
    installed_from_bundle: list[str] = []

    for item in manifest.get("skills", []):
        name = item.get("name")
        if not name:
            continue
        result: dict[str, Any] = {
            "name": name,
            "optional": bool(item.get("optional", True)),
            "purpose": item.get("purpose", ""),
            "status": "missing",
            "installed_path": None,
            "bundle_path": item.get("bundle_path"),
        }
        if name in installed:
            result["status"] = "installed"
            result["installed_path"] = str(installed[name])
        elif install_missing and item.get("bundle_path"):
            destination = skills_root / name
            copy_status = copy_bundled_skill(current_skill / item["bundle_path"], destination, force_install)
            result["status"] = copy_status
            if copy_status == "installed":
                result["installed_path"] = str(destination)
                installed_from_bundle.append(name)
            elif item.get("optional", True):
                missing_optional.append(name)
            else:
                missing_required.append(name)
        elif item.get("optional", True):
            missing_optional.append(name)
        else:
            missing_required.append(name)
        skill_results.append(result)

    plugin_results: list[dict[str, Any]] = []
    for plugin in manifest.get("plugins", []):
        status, note = plugin_status(plugin, home)
        plugin_results.append(
            {
                "name": plugin.get("name"),
                "id": plugin.get("id"),
                "optional": bool(plugin.get("optional", True)),
                "auto_install": False,
                "purpose": plugin.get("purpose", ""),
                "status": status,
                "note": note or plugin.get("note"),
            }
        )

    report = {
        "schema_version": 2,
        "checked_at": now(),
        "project_root": str(root.resolve()) if root else None,
        "codex_home": str(home),
        "skills_root": str(skills_root),
        "install_missing_skills": install_missing,
        "installed_from_bundle": installed_from_bundle,
        "missing_required": missing_required,
        "missing_optional": missing_optional,
        "skills": skill_results,
        "plugins": plugin_results,
        "restart_required": bool(installed_from_bundle),
    }
    if root:
        workflow = root.resolve() / ".ai-workflow"
        if workflow.exists():
            write_json(workflow / "context" / "skill-dependencies.json", report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", help="Optional project root containing .ai-workflow")
    parser.add_argument("--install-missing-skills", action="store_true", help="Install missing bundled skills into CODEX_HOME/skills")
    parser.add_argument("--no-install-missing-skills", action="store_true", help="Only report missing skills")
    parser.add_argument("--force-install", action="store_true", help="Overwrite an existing dependency skill directory")
    args = parser.parse_args()

    install_missing = args.install_missing_skills and not args.no_install_missing_skills
    root = Path(args.root).resolve() if args.root else None
    report = check_dependencies(root, install_missing, args.force_install)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
