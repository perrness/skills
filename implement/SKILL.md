---
name: implement
description: Make and verify an assigned change. Handle autonomous mechanical edits and explicitly requested direct execution of approved plans. Route other changes through orchestrate.
---

# Implement

## Choose the entry point

- **Assigned implementation or inline execution of a coordinated step** — work
  directly. The coordinator owns the interview, other phases and independent
  review. Never delegate, restart intake or ask the user to repeat decisions.

  If the launching prompt directly supplies an `external_phase_assignment`
  object, you are the assigned specialist and the runner is the coordinator.
  Follow `references/external-phase-v1.md` in the `orchestrate` skill without
  starting that workflow. Do not delegate, restart intake or ask about the
  workspace. Return the result JSON in place of the prose report.
- **Explicit standalone `$implement` of an approved plan** — work directly
  when the user requests execution without orchestration and has approved
  the matching plan. Verify the plan and approval against the current
  task, workspace, scope and acceptance checks. A file alone cannot
  establish approval. Stop after checking the change and reporting the
  result. If the plan or approval no longer applies, stop before editing
  and surface what needs to be resolved.
- **Other requests in the main chat** — follow `orchestrate` for mode
  selection and routing before editing. In autonomous mode, handle an
  unambiguous mechanical edit directly, such as a typo or adding a
  supplied display-list item. Run a focused check. Keep a previously
  settled brief.
- For a request limited to analysis, design, planning or review, use that phase
  and stop without implementing.

## Make and verify the change

1. Check applicable instructions, the assigned scope and existing edits. Protect
   other people's work. Verify any saved investigation or plan against the task,
   branch, base commit, status and current worktree before relying on it.
2. For behavior changes, exercise one observable example at a time through the
   public interface. Use `verify` to confirm the acceptance mapping or recover
   it from current project sources before editing. When practical, capture the
   original regression failure, then implement the smallest fix. For a
   mechanical edit, a targeted comparison or existing check may suffice.
3. Follow local architecture and naming. Keep unrelated refactors and new
   dependencies out of scope. If evidence invalidates the agreed approach or
   requires files outside your assignment, return the conflict to the coordinator
   before widening the change. In a direct mechanical edit, switch to
   `orchestrate` if the change turns out to be consequential. In standalone
   execution of an approved plan, stop and surface any newly discovered
   decision that falls outside the approval.
4. Cover relevant failure paths and regressions. Run focused tests first, then
   broader tests, builds, linting and static analysis as warranted. Diagnose
   failures, fix those caused by the change and rerun affected checks after
   the last edit. Use `verify` to report the exact behavior observed for each
   relevant example and retain evidence when needed. Never weaken a valid test
   to make a check pass.
5. Inspect the full scoped diff including new files. Compare it with the brief
   and check for accidental edits. Return the result to the coordinator when
   assigned. The coordinator selects and dispatches the independent review
   role using `pr-review` step 2.

Report what changed, key implementation decisions, checks actually run and their results, significant plan deviations, and remaining risks or limitations. Distinguish failures and skipped checks from successful runs. Do not commit, push, or create pull requests unless requested.
