---
name: plan
description: Turn a request or agreed design into ordered implementation steps and acceptance checks. Use for plan-only requests or as the planning phase of a coordinated change.
---

# Plan

If the launching prompt directly supplies an `external_phase_assignment`
object, you are the assigned specialist and the runner is the coordinator.
Follow `references/external-phase-v1.md` in the `orchestrate` skill without
starting that workflow. Do not delegate, restart intake or ask about the
workspace. Return the result JSON in place of the prose report.

1. Reuse verified investigation context. Check the task, branch, base commit and status of `.agent/investigation.md` and any existing plan before relying on them. Verify material findings against the current worktree and requirements. Use `investigate` only for important gaps.
2. Preserve settled design decisions. For a standalone plan with an important design choice, use `design` directly and include the recommendation. If delegated, return contradictions or missing decisions to the coordinator. Do not delegate.
3. Order steps by dependency. Prefer a small end-to-end behavior that can be demonstrated on its own before adding the next. For each step, give the affected paths and interfaces, blockers, expected change, verification command or observation, and expected result. Identify overlapping files that need a single owner.
4. Map the selected acceptance examples to steps and existing checks with
   expected observations, using `verify` for behavior changes. If there is no
   feature map, use checked project sources or identify a manual observation
   or coverage gap. Keep this step to planning. Address failure handling,
   compatibility, staged migrations, rollout and rollback when relevant.
   Identify risks, unresolved decisions and any approval needed before
   execution. Avoid unrelated refactoring or inventing commands that the
   project lacks.

If delegated, return the plan to the coordinator in your reply. Make no edits.
For standalone work, present the plan in chat unless a written handoff is requested.
For that handoff use `.agent/plan.md` at the repository root unless directed elsewhere. Start with `task`, `branch`, `base_commit` (HEAD when planned) and `status` (draft, ready, or explicitly approved). Never infer approval from a file alone. If an existing plan belongs to another task or ownership is unclear, leave it untouched and report in chat. Use these headings:

- Objective
- Proposed approach
- Design decisions and trade-offs
- Implementation steps
- Expected changes
- Testing and verification strategy
- Risks and open questions
- Acceptance criteria

Do not implement during this phase. For planning only, present the plan and stop.
