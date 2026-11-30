#!/usr/bin/env python3
"""Static consistency checks for the cross-host feature-devflow plugin repository."""

from __future__ import annotations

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
TEMPLATES_DIR = PLUGIN_DIR / "templates"
MAIN_SKILL = SKILLS_DIR / PLUGIN_NAME / "SKILL.md"
DISPATCH_REF = SKILLS_DIR / PLUGIN_NAME / "references" / "dispatch.md"

LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
ROLE_RE = re.compile(r"`(feature-devflow-[a-z-]+)`")


def parse_frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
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
    try:
        claude_mp = json.loads(CLAUDE_MARKETPLACE.read_text(encoding="utf-8"))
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
    except Exception as exc:
        errors.append(f"Invalid {CLAUDE_MARKETPLACE.relative_to(ROOT)}: {exc}")

    # 3. Host plugin manifests (Codex, Claude Code, Antigravity)
    versions: dict[str, str] = {}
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
        except Exception as exc:
            errors.append(f"Invalid {manifest_path.relative_to(ROOT)}: {exc}")

    # 4. Version alignment across all hosts, Claude marketplace, and main SKILL.md
    main_fm = parse_frontmatter(MAIN_SKILL)
    workflow_version = main_fm.get("workflow-version", "")
    versions["SKILL.md"] = workflow_version
    if claude_mp_version:
        versions["claude-marketplace"] = base_semver(claude_mp_version)

    unique_versions = {v for v in versions.values() if v}
    if len(unique_versions) != 1:
        errors.append(f"Version mismatch across manifests/SKILL.md: {versions}")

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
        if not fm.get("description"):
            errors.append(f"Missing description in {sfile.relative_to(ROOT)}")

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

    # 7. Template directory path & references in main SKILL.md
    main_text = MAIN_SKILL.read_text(encoding="utf-8")
    if not (MAIN_SKILL.parent / "../../templates").resolve().is_dir():
        errors.append("Relative template path '../../templates' from main SKILL.md does not exist")
    for tpl in sorted(TEMPLATES_DIR.glob("*.md")):
        if tpl.name not in main_text:
            errors.append(
                f"Template '{tpl.name}' is not referenced in {MAIN_SKILL.relative_to(ROOT)}"
            )

    # 8. Child roles referenced in dispatch.md exist under skills/
    dispatch_text = DISPATCH_REF.read_text(encoding="utf-8")
    for role in sorted(set(ROLE_RE.findall(dispatch_text))):
        if not (SKILLS_DIR / role / "SKILL.md").is_file():
            errors.append(f"Child role '{role}' referenced in dispatch.md has no skill directory")

    if errors:
        print("Plugin consistency check FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    resolved_ver = next(iter(unique_versions))
    print(
        f"Plugin consistency check PASSED "
        f"(name={PLUGIN_NAME}, version={resolved_ver}, "
        f"{len(HOST_MANIFESTS)} host manifests, {len(skill_dirs)} skills, "
        f"{len(list(TEMPLATES_DIR.glob('*.md')))} templates)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
