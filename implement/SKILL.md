---
name: implement
description: Start here when asked to make a change, fix a bug, or apply an approved plan. Coordinate investigation, planning, implementation, verification, and review as needed. Not for explanation, planning, or review alone.
---

# Implement

1. Read applicable repository instructions and inspect existing changes. For routine edits, proceed directly. Otherwise reuse verified context, calling `investigate` to resolve uncertainty and `plan` to settle significant design or rollout decisions. Before using `.agent/investigation.md` or `.agent/plan.md`, match the task, branch, base commit and status to the request and recheck assumptions against the current worktree. Honor approval boundaries without asking again for an unchanged, approved plan.
2. Make the smallest coherent change that meets the requirements. Follow established architecture, naming, and coding patterns; preserve existing behavior unless a change is intentional. Handle relevant error and edge cases. Keep unrelated refactors, speculative abstractions, and unnecessary dependencies out of the diff. If new evidence changes the approach, adapt the plan and communicate significant deviations; pause for any newly required approval.
3. Add or update focused tests for the intended behavior, regressions, and relevant failure paths. Run appropriate tests, builds, linting, and static analysis. Start with the narrowest checks that cover the change and broaden as risk or results warrant. Diagnose failures, fix those caused by the change, and rerun affected checks. Never weaken or remove valid tests to make checks pass.
4. Inspect the diff, including new files, for omissions and unintended changes. Delegate only independent, non-overlapping work that benefits from isolation. If you are a delegated worker, return results and outstanding review needs to the coordinator without delegating further.
5. For complex or high-risk work, the coordinator requests one independent, read-only review via `pr-review` or, if unavailable, a fresh reviewer. Supply requirements, acceptance criteria, repository instructions, exact diff scope, source and tests, not your conclusions. If independent review is unavailable, self-review and disclose the limitation. Verify findings, resolve actionable issues within scope, and rerun affected checks on the final diff.

Report what changed, key implementation decisions, checks actually run and their results, significant plan deviations, and remaining risks or limitations. Distinguish failures and skipped checks from successful runs. Do not commit, push, or create pull requests unless requested.
