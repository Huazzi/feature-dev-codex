# Feature DevFlow

[简体中文](README.md)

A cross-host AI coding agent plugin (supporting **Codex**, **Claude Code**, **Antigravity**, and standard Agent Skills) for medium-to-large feature development. It splits a requirement into small, independently verifiable modules, prioritizes existing repository code and mature public practice for each module, and writes a human-reviewable plan (in Chinese). After explicit approval it implements module by module under team conventions, followed by an independent read-only review. Recoverable planning files and two explicit approval gates control key decisions.

> Best for feature work that involves design trade-offs, cross-file changes, or risk control. It is not intended for simple tasks with a single, clearly defined change.

## Quick Start

In a **new task** after installation, describe the feature to build and explicitly invoke the Skill:

```text
Use feature-devflow to plan and build a user login feature.
Explore the current state, split it into modules, and verify what can be reused first; do not modify production code until I approve the plan.
```

For medium-complexity or high-risk tasks, the plugin explores the current state and splits the requirement into modules, verifies reusable existing implementations and public practice per module, then produces a Chinese review document and waits for your approval. Only then does it implement module by module, and it independently reviews the resulting changes.

## Included Skills

- `feature-devflow`: the orchestrator and the only role permitted to modify production code, tests, and planning files.
- `feature-devflow-explorer`: internal read-only codebase-exploration role (invoked by the orchestrator) that finds reusable implementations and project conventions.
- `feature-devflow-researcher`: internal read-only engineering-practice research role (invoked by the orchestrator) that finds existing implementations and firsthand accounts, explains mechanisms and flows, and verifies applicability.
- `feature-devflow-architect`: internal read-only architecture role (invoked by the orchestrator) that advises on a single module or coupled module group.
- `feature-devflow-reviewer`: internal read-only post-implementation review role (invoked by the orchestrator) that checks defects, conformance to project conventions, and unneeded complexity.

## Recommended Review Dependency

`feature-devflow-reviewer` prefers the `open-code-review-delegate` skill with `ocr delegate` to obtain deterministic reviewable files, exclusion reasons, and rule groups. This dependency is not bundled with this plugin; for the best review path, install the `open-code-review-delegate` skill separately and make sure `ocr delegate` runs locally.

If that skill or `ocr delegate` is unavailable, `feature-devflow-reviewer` still falls back internally to read-only Git-based or complete diff artifact review and reports that OCR rules and exclusions were unavailable.

## When to Use It

Explicitly use `feature-devflow` when the work involves:

- multi-file feature development, or new APIs, data flows, or cross-layer logic;
- work where the repository may already contain a similar implementation, or that is a general technical problem (verification codes, idempotency, caching), so reuse should come before design;
- a need to retain exploration findings, decisions, and implementation progress in the repository;
- high-risk changes involving authentication, authorization, migrations, concurrency, payments, or similar concerns.

For typo fixes or low-risk, single-file changes with clear behavior, a direct request is usually more efficient and does not require the full workflow.

## Workflow

For medium-complexity and high-risk work, `feature-devflow` follows a **five-step workflow** with two approval gates. Independent modules follow dependency order; choices sharing state or consistency requirements are designed jointly before module-by-module implementation. Multiple lenses examine the current module or coupled group so an early storage choice does not silently constrain later modules.

1. **Explore and split**: define user operations, results, and constraints; inspect entry points, call chains, and reusable implementations. Use written rules or create a conventions card when none exist. Distinguish business requirements, current explicit technical constraints, historical choices, and verified repository facts. Past approval alone does not prove necessity; current constraints remain binding. Record module responsibilities, dependencies, and acceptance scenarios, and clarify material ambiguities.
2. **Verify reuse per module**: inspect existing implementations and infrastructure, then public practice. For stateful work, establish lifetime, loss/retry behavior, atomic operations, and audit requirements before selecting storage. Adopt a sufficient simple candidate; justify extra complexity with a concrete gap and remedy. Unknowns are not rejection evidence. Compare shared choices jointly, dispatch architects for real trade-offs, and preserve research questions, sources, and child evidence in `findings.md`.
3. **Write a plan that is easy to review**: produce `architecture.md` for agents and `design-review.md` for humans, explaining behavior before decisions. Check for circular reasons, unsupported source claims, local defects used to reject whole mechanisms, and candidates that miss the actual choice. Failed checks return to the affected design choices; this is an agent check, not another approval gate. **Gate 1 approves the plan.**
4. **Implement module by module under team conventions**: before each module, declare the applicable rules, the reference implementation, and the files expected to change; place new code where the reference implementation lives; verify each module before the next and record `verified / partial / failed`. When the plan conflicts with the code, return only to the affected module.
5. **Verify and review**: verify success, boundary, and failure scenarios per module, run the cross-module main flow, and check existing callers and tests; then an independent `feature-devflow-reviewer` pass. **Gate 2 decides the review disposition.**

Child agents are read-only and return structured reports. Only the orchestrator edits source code and planning files, preventing concurrent write conflicts. The number of child agents scales with a module's uncertainty (high-risk work uses three lenses), and Step 2 short-circuits redundant explorer or architect dispatches when Step 1 already verified local callers/reuse or when a module has no genuine design trade-off.

Public-practice research prioritizes concrete open-source implementations, product implementation guides, and firsthand engineering accounts, explaining mechanisms, flows, and applicability before checking platform/protocol capabilities and safety requirements. Norms or API names alone do not answer an engineering choice. When no direct example is found, record the search scope, distinguish documented capabilities from inferred combinations, and retain actionable checks.

## Approval Gates

This plugin does not silently advance critical decisions:

- **Gate 1 (plan approval)**: medium-complexity and high-risk work must present `design-review.md` and receive explicit approval before production-code changes begin. Decisions include new tables, migrations, dependencies or stores, proposed changes to historical choices or current constraints, and material joint choices. Revisit all affected modules when adjusting the plan, and synchronize both plan documents and the task plan.
- Review items start with a recommendation, evidence, and costs; alternatives appear only for real trade-offs. Track technical checks in `task_plan.md` with next actions, required input, completion conditions, and affected modules; keep evidence in `findings.md`. Essential unresolved facts keep the plan a discussion draft even if its direction is approved. Implementation and environment checks that do not change the approach remain due at their relevant later steps.
- **Gate 2 (review disposition)**: post-implementation review findings must first be presented to the user; the user must approve their disposition before review-driven fixes are made or the task is declared complete. When Gate 2 fixes materially alter public interfaces, shared contracts, concurrency/state logic, or security-sensitive paths, a focused incremental re-review runs on the fix diff before completion.
- Gate 1 cannot be skipped for high-risk work, even when the user asks to "just do it."
- Business clarifications and technical evidence requests are not gates; they can arise throughout planning without waiting for Gate 1.

High-risk work includes authentication, authorization, secrets, PII, payments, irreversible writes or deletions, database or data migrations, public API or compatibility changes, concurrent or distributed behavior, security-sensitive changes, and broad cross-system refactors.

## Persistent Planning

Each feature uses its own project-local planning directory, with **one clear owner per file and lazy creation by step** (avoiding duplicate tables and empty templates on early stops):

```text
.planning/<feature-slug>/
  task_plan.md       # Step 1: task state, module split, acceptance scenarios, technical checks, gate status
  findings.md        # Step 1: verified facts, classified inputs, reuse/candidate/research evidence, pre-Gate-1 check
  design-review.md   # Step 3: Chinese plan for human review, Gate 1 decision list, complexity justification
  architecture.md    # Step 3: agent implementation blueprint (approved approach, file map, interfaces, test commands)
  progress.md        # Step 4: implementation declarations, acceptance scenario results, deviations
  review.md          # Step 5: independent reviewer reports, findings, Gate 2 disposition
```

When resuming after context compaction or in a new session, the orchestrator recovers state in a fixed order (`task_plan.md` → `progress.md` in Steps 4–5 → active module sections in `architecture.md` / `findings.md`) so key decisions are never lost.

When the repository has no written rules, the plugin also creates a project-level `.planning/conventions.md` (a conventions card) recording package structure, layering, naming, exception and response models, HTTP calls, and test style, each with a sample file path, for reuse by later features.

The plugin is compatible with the `.planning/` file protocol used by `planning-with-files` and `planning-with-files-zh`. It maintains the same files even when neither Skill is installed.

## Repository Structure

One shared source tree with zero-duplication manifests for Codex, Claude Code, and Antigravity:

```text
.agents/plugins/marketplace.json            # Codex Marketplace manifest
.claude-plugin/marketplace.json             # Claude Code Marketplace manifest
plugins/
  feature-devflow/
    .codex-plugin/plugin.json               # Codex plugin manifest
    .claude-plugin/plugin.json              # Claude Code plugin manifest
    plugin.json                             # Antigravity plugin manifest
    skills/                                 # Shared Skills (5)
    templates/                              # Shared planning templates (7)
docs/                                       # Redesign notes and acceptance cases
scripts/
  check-plugin.py                           # Multi-host static consistency check
README.md
README-En.md
ATTRIBUTION.md
```

## Installation and Usage

### 1. Codex

**Desktop App (Recommended)**:
1. Open Codex → **Plugins** → **Add** → **Add Marketplace** → **Add from a repository**.
2. Enter the repository URL, click **Sync**, then install **Feature DevFlow** under **Huazzi Plugins**.
3. Start a new Codex task to use it.

**CLI**:

```bash
codex plugin marketplace add Huazzi/feature-devflow --ref master
codex plugin list --marketplace huazzi-plugins --available
codex plugin add feature-devflow@huazzi-plugins
```

Or add a local checkout:

```bash
codex plugin marketplace add /path/to/feature-devflow
codex plugin add feature-devflow@huazzi-plugins
```

### 2. Claude Code

Add this repository as a Marketplace and install the plugin:

```bash
claude plugin marketplace add Huazzi/feature-devflow
claude plugin install feature-devflow@huazzi-plugins
```

Or load the local plugin directory directly during development:

```bash
claude --plugin-dir /path/to/feature-devflow/plugins/feature-devflow
```

### 3. Antigravity

Copy or symlink `plugins/feature-devflow/` into Antigravity's user plugins directory:

```bash
ln -s /path/to/feature-devflow/plugins/feature-devflow ~/.gemini/config/plugins/feature-devflow
```

Confirm **Feature DevFlow** is enabled on Antigravity's **Customizations / Plugins** page and start a new conversation.

### 4. Standard Agent Skills

For other `SKILL.md`-compatible agents, link `plugins/feature-devflow/skills/*` into `~/.agents/skills/` (keeping `templates/` accessible at `../../templates/` relative to the main skill, or installing the full plugin folder).

### Invoking the Plugin

For stable, predictable behavior, explicitly name the Skill in your request:

```text
Use feature-devflow to plan this feature.
```

Or in Chinese:

```text
使用 feature-devflow 执行高风险功能开发流程。
```

## Maintenance and Validation

After updating any Skill, template, or host manifest, run the static consistency check from the repository root (validates all three host manifests, version alignment, relative Markdown links, template references, and child role directories):

```bash
python3 scripts/check-plugin.py
```

`check-plugin.py` compares base semantic versions against `SKILL.md`, so Codex cachebuster suffixes (`+codex.*`) are handled cleanly.

## Attribution

This plugin is an independent cross-host workflow implementation inspired by the workflow structure of Anthropic Claude Code's `feature-dev` plugin, and it borrows some mechanisms from [github/spec-kit](https://github.com/github/spec-kit) (the clarification question format, the complexity justification table, and `NEEDS CLARIFICATION` markers). This repository does not include source files, commands, or agent definitions from these projects. See [ATTRIBUTION.md](ATTRIBUTION.md).
