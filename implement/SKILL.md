---
name: implement
description: Make and verify an authorized software change with a focused diff and behavior tests. Use for requests to implement features, fix bugs, or apply an approved plan. For straightforward edits, implement and verify directly; for substantial changes, use existing investigation and plan context and request independent review when risk warrants it.
---

# Implement

1. Read applicable repository instructions. Use the current investigation and plan, including `.agent/investigation.md` and `.agent/plan.md` if present and relevant. Recheck important assumptions against the code, acceptance criteria, and existing worktree changes. If uncertainty or risk materially affects the approach, investigate or plan before editing. Observe approval boundaries.
2. Make the smallest coherent change that meets the requirements. Follow established architecture, naming, and coding patterns; preserve existing behavior unless a change is intentional. Handle relevant error and edge cases. Keep unrelated refactors, speculative abstractions, and unnecessary dependencies out of the diff. If new evidence changes the approach, adapt the plan and communicate significant deviations; pause for any newly required approval.
3. Add or update focused tests for the intended behavior, regressions, and relevant failure paths. Run appropriate tests, builds, linting, and static analysis. Start with the narrowest checks that cover the change and broaden as risk or results warrant. Diagnose failures, fix those caused by the change, and rerun affected checks. Never weaken or remove valid tests to make checks pass.
4. Inspect the diff, including new files, for omissions and unintended changes. Use built-in subagents only for independent, clearly scoped work that benefits from isolation or parallelism. Assign non-overlapping edits unless explicitly coordinated.
5. For complex or high-risk work, use `pr-review` on the implementation diff for a fresh, read-only review. If the skill is unavailable, delegate the same review to an available built-in reviewer with fresh context; if independent review is unavailable, do a separate self-review and disclose the limitation. Give the reviewer the requirements, acceptance criteria, applicable repository instructions, exact diff scope, and source and test access, not your conclusions. Verify findings, resolve actionable issues within scope, and verify the resulting diff again.

Report what changed, key implementation decisions, checks actually run and their results, significant plan deviations, and remaining risks or limitations. Distinguish failures and skipped checks from successful runs. Do not commit, push, or create pull requests unless requested.
