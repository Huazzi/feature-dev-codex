# Dispatch Reference

How many child agents to create, which lenses they take, and what to put in each prompt.

## Creating a Child Agent

Every child agent is read-only. Its prompt envelope always contains the project root, the role, its scope (a module, or coupled modules whose state choices must be designed together), the relevant classified inputs from `findings.md`, and absolute paths for any reference it must follow.

Roles live in `roles/` beside this skill's `SKILL.md`: `explorer.md`, `researcher.md`, `architect.md`, `reviewer.md`.

- **Claude Code**: use the plugin's agent type `feature-devflow-<role>` (may appear as `feature-devflow:feature-devflow-<role>`). It embeds the role instructions and restricts tools to read-only sets for explorer, researcher, and architect; reviewer adds `Bash` (Git/`ocr`) and `Skill`, so its no-edit rule stays instruction-enforced.
- **Antigravity (and hosts with dynamic read-only subagent definitions)**: define or invoke a read-only subagent (write tools disabled) for explorer, researcher, and architect, passing the absolute path of `roles/<role>.md`. Enable command execution only for reviewer (needed for Git/`ocr`), keeping its no-edit rule instruction-enforced.
- **Codex and other hosts (or fallback)**: create a general-purpose subagent, pass the absolute path of `roles/<role>.md`, and instruct it to read and follow that file without editing anything (instruction-enforced read-only).

## Scaling

Lens count follows uncertainty, never a fixed quota. Short-circuit redundant dispatches when verified evidence already covers the module. Steps 1 and 5 cover the whole change and follow the task class; Step 2 follows each module's own risk, so standard modules inside a high-risk task use the standard counts.

| Situation | Agents |
| --- | --- |
| Step 1, whole requirement | Medium: 2 explorers. High risk: 3 explorers. |
| Step 2, module that only reuses or lightly extends existing code | 0–1 explorer (skip if Step 1 already verified the callers and reusable code), 0 architects. |
| Step 2, module with a real design choice | 0–1 explorer (skip if Step 1 already verified local code and primitives), plus 1 researcher for a general technical problem, plus 2 architects; add the risk architect only when the module itself is `high-risk`. |
| Step 5, review | Medium: 2 reviewers. High risk: 3 reviewers. |

## Step 1: Explorer Lenses (whole requirement)

- Entry points and call chain: where the feature touches the system today.
- Similar features and reusable implementations: what earlier work already solves.
- Conventions and test boundaries: written rules, structure, test style, risk areas.

Medium work uses the first two lenses; the third joins for high-risk work or when no written rules exist.

Prompt: the feature request, the lens, and a request for a concise structured report with file references. For each key user action in the scope, ask explorers to trace a current caller of the same or closest behavior from its entry point to the relevant request, response, and failure handling. If no caller exists, record where they looked and the capability still missing. For a proposed shared change, identify an existing caller and the behavior it relies on. Record the verified call paths and compatibility expectations in `findings.md`.

## Step 2: Module Lenses

**Explorer**: the scope, earlier conclusions with their sources and proposed/approved status, and the question "what in this repository already does this, and how is it called, configured, and error-handled?" Include applicable primitives for the actual state, atomicity, or throttling needs, each with an existing caller. A candidate technology is not itself a requirement.

**Researcher**: for a module that introduces new state, storage, locking, concurrency, or throttling, and for any other general technical problem, even when existing infrastructure is reused. Supply the open engineering choice, behavioral requirements, current constraints, and separately labeled historical choices. Remove private identifiers while preserving relevant protocols, integration boundaries, deployment limits, and user interaction requirements. Ask for concrete implementations and firsthand practice that solve the behavior, not a defense of a chosen mechanism.

**Research handoff**: preserve questions/queries, sources with supported claims and limits, and child reports or source-backed excerpts in `findings.md`. Before passing research to architects, check that it explains how a candidate works, what existing practice demonstrates, why it may fit, and which conditions would invalidate it. Generic norms, API names, or a list of URLs alone do not answer solution discovery: return the unanswered choice for targeted research. When direct evidence remains unavailable, hand off an explicitly provisional report with search limits, documented building blocks versus inferred combinations, and technical checks under the clarification protocol; do not certify it as established practice.

**Architect** lenses, each scoped to the module or coupled group and given the explorer and researcher evidence, classified inputs, applicable state/failure requirements, and the absolute path of `references/decision-evidence.md`:

- Simplest reuse: evaluate whether the simplest plausible candidate meets the requirements; recommend it when sufficient.
- Maintainable: readability, extension points, fit with the existing layering.
- Risk and compatibility (`high-risk` modules only): security, migration, rollback, concurrency.

Collect explorer/researcher evidence before dispatching architects. Skip architects when a module clearly reuses or lightly extends existing code with no genuine design trade-off. Advice covers the assigned scope and shared choices; unrelated whole-feature redesign is out of scope.

### Failure Walkthrough for Material Choices

Ask the architect for the concrete request, failure, or retry most likely to invalidate the recommendation. Before accepting the advice, follow that scenario from the user's action to the observable result. At each step the choice depends on, identify what the public example demonstrates, what an existing repository caller actually does, or which contract is still assumed.

When recommending that several changes commit together, interrupt the flow between the changes that justify that boundary. Explain what remains after a known failure, what the user can do on retry, and whether that guarantee is required or proposed. Cover an unknown commit outcome separately when it changes the answer.

Check available code or sources for any missing link. If it still depends on outside evidence, record the specific sample or check needed and what result would change the choice, and keep the choice provisional in both plan files. Preserve the walkthrough briefly in `findings.md` and carry its decisive step, user-visible consequence, and status into `design-review.md`.

## Step 5: Reviewer Lenses

Correctness and regression; architecture, conventions, and unneeded complexity; tests, security, and migration (the third lens joins for high-risk work; medium work covers it inside the first two).

Reviewer envelope:

- Project root.
- Review lens as emphasis, not exclusion.
- Target selector: workspace, commit hash, or `from`/`to` refs.
- Relevant plan files (`architecture.md`, `design-review.md`), the repository rules or `conventions.md`, and verification already run.
- Optional background, a repeatable diff command, or a diff artifact.

Leave file selection and exclusions to the reviewer unless the user narrowed the scope.
