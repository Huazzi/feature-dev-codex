#!/usr/bin/env python3
"""Static consistency checks for the feature-dev-codex plugin repository."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKETPLACE_JSON = ROOT / ".agents" / "plugins" / "marketplace.json"
PLUGIN_DIR = ROOT / "plugins" / "feature-dev-codex"
PLUGIN_JSON = PLUGIN_DIR / ".codex-plugin" / "plugin.json"
SKILLS_DIR = PLUGIN_DIR / "skills"
TEMPLATES_DIR = PLUGIN_DIR / "templates"
MAIN_SKILL = SKILLS_DIR / "feature-dev-codex" / "SKILL.md"
DISPATCH_REF = SKILLS_DIR / "feature-dev-codex" / "references" / "dispatch.md"

LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
ROLE_RE = re.compile(r"`(feature-dev-code-[a-z-]+)`")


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


def main() -> int:
    errors: list[str] = []

    # 1. Marketplace & plugin JSON
    try:
        marketplace = json.loads(MARKETPLACE_JSON.read_text(encoding="utf-8"))
        for entry in marketplace.get("plugins", []):
            src = entry.get("source", {})
            if src.get("source") == "local":
                target = (ROOT / src["path"]).resolve()
                if not target.is_dir():
                    errors.append(f"marketplace.json local plugin path missing: {src['path']}")
    except Exception as exc:
        errors.append(f"Invalid {MARKETPLACE_JSON.relative_to(ROOT)}: {exc}")

    plugin_version = None
    try:
        plugin = json.loads(PLUGIN_JSON.read_text(encoding="utf-8"))
        plugin_version = str(plugin.get("version", "")).strip()
        if not plugin_version:
            errors.append("plugin.json missing non-empty version")
    except Exception as exc:
        errors.append(f"Invalid {PLUGIN_JSON.relative_to(ROOT)}: {exc}")

    # 2. Version alignment between plugin.json (base semver) and main SKILL.md
    main_fm = parse_frontmatter(MAIN_SKILL)
    workflow_version = main_fm.get("workflow-version", "")
    base_plugin_version = plugin_version.split("+", 1)[0] if plugin_version else ""
    if base_plugin_version and workflow_version != base_plugin_version:
        errors.append(
            f"Version mismatch: plugin.json base version '{base_plugin_version}' "
            f"(raw '{plugin_version}'), SKILL.md metadata.workflow-version has '{workflow_version}'"
        )

    # 3. Skill frontmatter & directory name alignment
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

    # 4. Relative Markdown links inside plugins/feature-dev-codex/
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

    # 5. Template directory path & references in main SKILL.md
    main_text = MAIN_SKILL.read_text(encoding="utf-8")
    if not (MAIN_SKILL.parent / "../../templates").resolve().is_dir():
        errors.append("Relative template path '../../templates' from main SKILL.md does not exist")
    for tpl in sorted(TEMPLATES_DIR.glob("*.md")):
        if tpl.name not in main_text:
            errors.append(
                f"Template '{tpl.name}' is not referenced in {MAIN_SKILL.relative_to(ROOT)}"
            )

    # 6. Child roles referenced in dispatch.md exist under skills/
    dispatch_text = DISPATCH_REF.read_text(encoding="utf-8")
    for role in sorted(set(ROLE_RE.findall(dispatch_text))):
        if not (SKILLS_DIR / role / "SKILL.md").is_file():
            errors.append(f"Child role '{role}' referenced in dispatch.md has no skill directory")

    if errors:
        print("Plugin consistency check FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(
        f"Plugin consistency check PASSED "
        f"(version {plugin_version}, {len(skill_dirs)} skills, "
        f"{len(list(TEMPLATES_DIR.glob('*.md')))} templates)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
