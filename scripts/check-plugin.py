#!/usr/bin/env python3
"""Static consistency checks for the cross-host feature-devflow plugin repository."""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN_NAME = "feature-devflow"
PLUGIN_DIR = ROOT / "plugins" / PLUGIN_NAME

CODEX_MARKETPLACE = ROOT / ".agents" / "plugins" / "marketplace.json"
CLAUDE_MARKETPLACE = ROOT / ".claude-plugin" / "marketplace.json"
HOST_MANIFESTS = {
    "codex": PLUGIN_DIR / ".codex-plugin" / "plugin.json",
    "claude-code": PLUGIN_DIR / ".claude-plugin" / "plugin.json",
    "antigravity": PLUGIN_DIR / "plugin.json",
}

SKILLS_DIR = PLUGIN_DIR / "skills"
MAIN_SKILL_DIR = SKILLS_DIR / PLUGIN_NAME
MAIN_SKILL = MAIN_SKILL_DIR / "SKILL.md"
TEMPLATES_DIR = MAIN_SKILL_DIR / "templates"
ROLES_DIR = MAIN_SKILL_DIR / "roles"
DISPATCH_REF = MAIN_SKILL_DIR / "references" / "dispatch.md"

LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def parse_frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}
    fields: dict[str, str] = {}
    for line in text[4:end].splitlines():
        m = re.match(r"^\s*([a-zA-Z0-9_-]+):\s*(.+?)\s*$", line)
        if m:
            fields[m.group(1)] = m.group(2).strip().strip("'\"")
    return fields


def base_semver(version: str) -> str:
    return version.split("+", 1)[0].strip()


def main() -> int:
    errors: list[str] = []

    # 1. Codex marketplace JSON
    try:
        codex_mp = json.loads(CODEX_MARKETPLACE.read_text(encoding="utf-8"))
        entries = codex_mp.get("plugins", [])
        if not any(e.get("name") == PLUGIN_NAME for e in entries):
            errors.append(f"{CODEX_MARKETPLACE.relative_to(ROOT)} missing plugin '{PLUGIN_NAME}'")
        for entry in entries:
            src = entry.get("source", {})
            if isinstance(src, dict) and src.get("source") == "local":
                target = (ROOT / src["path"]).resolve()
                if not target.is_dir():
                    errors.append(f"Codex marketplace local path missing: {src['path']}")
    except Exception as exc:
        errors.append(f"Invalid {CODEX_MARKETPLACE.relative_to(ROOT)}: {exc}")

    # 2. Claude Code marketplace JSON
    claude_mp_version = None
    claude_mp_description = None
    try:
        claude_mp = json.loads(CLAUDE_MARKETPLACE.read_text(encoding="utf-8"))
        if not str(claude_mp.get("description", "")).strip():
            errors.append(f"{CLAUDE_MARKETPLACE.relative_to(ROOT)} missing top-level description")
        entries = claude_mp.get("plugins", [])
        matched = [e for e in entries if e.get("name") == PLUGIN_NAME]
        if not matched:
            errors.append(f"{CLAUDE_MARKETPLACE.relative_to(ROOT)} missing plugin '{PLUGIN_NAME}'")
        else:
            src = matched[0].get("source", "")
            if isinstance(src, str) and src.startswith("."):
                target = (ROOT / src).resolve()
                if not target.is_dir():
                    errors.append(f"Claude Code marketplace path missing: {src}")
            claude_mp_version = str(matched[0].get("version", "")).strip()
            claude_mp_description = str(matched[0].get("description", "")).strip()
    except Exception as exc:
        errors.append(f"Invalid {CLAUDE_MARKETPLACE.relative_to(ROOT)}: {exc}")

    # 3. Host plugin manifests (Codex, Claude Code, Antigravity)
    versions: dict[str, str] = {}
    descriptions: dict[str, str] = {}
    keywords_by_host: dict[str, list[str]] = {}
    for host, manifest_path in HOST_MANIFESTS.items():
        if not manifest_path.is_file():
            errors.append(f"Missing {host} manifest: {manifest_path.relative_to(ROOT)}")
            continue
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            if data.get("name") != PLUGIN_NAME:
                errors.append(
                    f"{host} manifest name '{data.get('name')}' != '{PLUGIN_NAME}'"
                )
            ver = str(data.get("version", "")).strip()
            if not ver:
                errors.append(f"{host} manifest missing non-empty version")
            else:
                versions[host] = base_semver(ver)
            desc = str(data.get("description", "")).strip()
            if not desc:
                errors.append(f"{host} manifest missing non-empty description")
            else:
                descriptions[host] = desc
            if "keywords" in data:
                keywords_by_host[host] = list(data["keywords"])
            if host == "antigravity" and "logo" in data:
                logo = str(data["logo"]).strip()
                logo_path = (PLUGIN_DIR / logo).resolve()
                allowed_exts = {".png", ".svg", ".jpg", ".jpeg", ".webp"}
                if (
                    not logo
                    or logo.startswith(("/", "http://", "https://"))
                    or Path(logo).suffix.lower() not in allowed_exts
                    or not logo_path.is_relative_to(PLUGIN_DIR.resolve())
                    or not logo_path.is_file()
                ):
                    errors.append(
                        f"antigravity manifest invalid logo '{logo}' (must be an existing relative asset)"
                    )
        except Exception as exc:
            errors.append(f"Invalid {manifest_path.relative_to(ROOT)}: {exc}")

    # 4. Version, description, and keywords alignment across manifests and SKILL.md
    main_fm = parse_frontmatter(MAIN_SKILL)
    workflow_version = main_fm.get("workflow-version", "")
    versions["SKILL.md"] = workflow_version
    if claude_mp_version:
        versions["claude-marketplace"] = base_semver(claude_mp_version)
    if claude_mp_description:
        descriptions["claude-marketplace"] = claude_mp_description

    unique_versions = {v for v in versions.values() if v}
    if len(unique_versions) != 1:
        errors.append(f"Version mismatch across manifests/SKILL.md: {versions}")

    if len(set(descriptions.values())) != 1:
        errors.append(f"Description mismatch across manifests: {descriptions}")

    if len({tuple(sorted(kws)) for kws in keywords_by_host.values()}) > 1:
        errors.append(f"Keywords mismatch across manifests: {keywords_by_host}")

    # 5. Skill frontmatter & directory name alignment
    skill_dirs = sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir())
    for sdir in skill_dirs:
        sfile = sdir / "SKILL.md"
        if not sfile.is_file():
            errors.append(f"Missing SKILL.md in {sdir.relative_to(ROOT)}")
            continue
        fm = parse_frontmatter(sfile)
        if fm.get("name") != sdir.name:
            errors.append(
                f"Skill name mismatch in {sfile.relative_to(ROOT)}: "
                f"frontmatter '{fm.get('name')}' != dir '{sdir.name}'"
            )
        skill_desc = fm.get("description", "")
        if not skill_desc:
            errors.append(f"Missing description in {sfile.relative_to(ROOT)}")
        elif len(skill_desc) > 1024:
            errors.append(
                f"Description in {sfile.relative_to(ROOT)} exceeds 1024 chars ({len(skill_desc)})"
            )

    # 6. Relative Markdown links inside plugins/feature-devflow/
    for md in sorted(PLUGIN_DIR.rglob("*.md")):
        text = md.read_text(encoding="utf-8")
        for target in LINK_RE.findall(text):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            rel_path = target.split("#", 1)[0]
            if not rel_path:
                continue
            resolved = (md.parent / rel_path).resolve()
            if not resolved.exists():
                errors.append(
                    f"Broken link in {md.relative_to(ROOT)}: '{target}' "
                    f"(resolved to {resolved})"
                )
            # Skills must stay self-contained: hosts may install or cache a
            # skill directory on its own, so links must not leave it.
            if md.is_relative_to(SKILLS_DIR):
                skill_root = SKILLS_DIR / md.relative_to(SKILLS_DIR).parts[0]
                if not resolved.is_relative_to(skill_root.resolve()):
                    errors.append(
                        f"Link escapes its skill directory in {md.relative_to(ROOT)}: '{target}'"
                    )
            elif md.parent.name == "claude-agents":
                errors.append(
                    f"Relative link in generated agent {md.relative_to(ROOT)}: '{target}' "
                    "(role files must not use relative links)"
                )

    # 7. Templates live inside the main skill and are all referenced by it
    main_text = MAIN_SKILL.read_text(encoding="utf-8")
    if not TEMPLATES_DIR.is_dir():
        errors.append(f"Template directory missing: {TEMPLATES_DIR.relative_to(ROOT)}")
    for tpl in sorted(TEMPLATES_DIR.glob("*.md")):
        if tpl.name not in main_text:
            errors.append(
                f"Template '{tpl.name}' is not referenced in {MAIN_SKILL.relative_to(ROOT)}"
            )

    # 8. Role files are listed in dispatch.md, and Claude Code agents are in sync
    dispatch_text = DISPATCH_REF.read_text(encoding="utf-8")
    role_files = sorted(ROLES_DIR.glob("*.md"))
    if not role_files:
        errors.append(f"No role files in {ROLES_DIR.relative_to(ROOT)}")
    for role_file in role_files:
        if f"`{role_file.name}`" not in dispatch_text:
            errors.append(f"Role file '{role_file.name}' is not listed in dispatch.md")
        if role_file.read_text(encoding="utf-8").startswith("---"):
            errors.append(
                f"Role file {role_file.relative_to(ROOT)} has frontmatter; roles are not skills"
            )

    spec = importlib.util.spec_from_file_location("sync_agents", ROOT / "scripts" / "sync-agents.py")
    sync_agents = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sync_agents)  # type: ignore[union-attr]
    for problem in sync_agents.stale_agents():
        errors.append(f"Claude Code agent out of sync: {problem} (run scripts/sync-agents.py)")

    claude_manifest = json.loads(HOST_MANIFESTS["claude-code"].read_text(encoding="utf-8"))
    declared = set(claude_manifest.get("agents", []))
    expected = {
        f"./{sync_agents.agent_path(role).relative_to(PLUGIN_DIR).as_posix()}"
        for role in sync_agents.ROLES
    }
    if declared != expected:
        errors.append(
            f"Claude Code manifest 'agents' {sorted(declared)} != generated agents {sorted(expected)}"
        )

    if errors:
        print("Plugin consistency check FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    resolved_ver = next(iter(unique_versions))
    skill_label = "skill" if len(skill_dirs) == 1 else "skills"
    print(
        f"Plugin consistency check PASSED "
        f"(name={PLUGIN_NAME}, version={resolved_ver}, "
        f"{len(HOST_MANIFESTS)} host manifests, {len(skill_dirs)} {skill_label}, "
        f"{len(role_files)} roles, {len(list(TEMPLATES_DIR.glob('*.md')))} templates)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
