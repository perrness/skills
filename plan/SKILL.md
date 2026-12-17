---
name: plan
description: Use when asked how to implement a change, to compare approaches, or to produce a plan without editing code. Also use as a design phase for substantial changes coordinated by implement. Start with implement when asked to execute a plan.
---

# Plan

1. Reuse verified investigation context. Check the task, branch, base commit and status of `.agent/investigation.md` and any existing plan before relying on them. Verify material findings against the current worktree and requirements. Use `investigate` only for important gaps.
2. Choose the simplest approach that meets the requirements and fits existing architecture and conventions. Consider alternatives only where trade-offs matter; explain why the chosen approach wins. Avoid speculative abstractions and unrelated refactoring.
3. Turn the approach into ordered steps. Identify affected files, components, interfaces, and dependencies. Address error handling, edge cases, backward compatibility, migrations, rollout, and operational impact where relevant.
4. Define observable acceptance criteria and map them to appropriate tests and other verification. Identify risks, unresolved decisions, and any approval needed before execution. Seek independent design evaluation when useful and validate it against the evidence. If delegated, work directly and return the plan without further delegation.

For substantial work where writing is allowed, use `.agent/plan.md` at the repository root. Start with `task`, `branch`, `base_commit` (HEAD when planned) and `status` (draft, ready, or explicitly approved). Never infer approval from a file alone. If an existing plan belongs to another task or ownership is unclear, leave it untouched and report in chat. Use these headings:

- Objective
- Proposed approach
- Design decisions and trade-offs
- Implementation steps
- Expected changes
- Testing and verification strategy
- Risks and open questions
- Acceptance criteria

For smaller tasks, keep the plan in context or report it briefly. Do not implement during this phase. For planning only, present the plan and stop. Otherwise return control to the implementation coordinator with any unresolved decisions or approval requirements.
