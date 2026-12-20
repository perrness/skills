---
name: implement
description: Make and verify an assigned change, fix a bug, or apply an approved plan. Handle mechanical edits directly and route new nontrivial requests through orchestrate.
---

# Implement

## Choose the entry point

- **Assigned implementation or inline execution of a coordinated step** — work
  directly. The coordinator owns the interview, other phases and independent
  review. Never delegate, restart intake or ask the user to repeat decisions.
- **New request in the main chat** — handle an unambiguous mechanical edit
  directly, such as a typo or adding a supplied display-list item. Run a focused
  check. For behavior changes, uncertain impact or an explicit workflow request,
  use `orchestrate` before editing. Keep a previously settled brief.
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
   before widening the change. In a direct edit, switch to `orchestrate` if the
   change turns out to be consequential.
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
