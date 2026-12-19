# Clean up eligible local task resources

## Establish eligibility

Require [merge proof](merge.md#verify-the-merge) for the exact task and PR
before any cleanup. For an explicit cleanup request, recover the scoped
merged PRs and verify them without publishing or merging. During a merge
request, use only the proof for merges performed and confirmed during that
invocation. If the user asked to keep the worktree, also keep its associated
branch.

Verify creation by this workflow separately for each candidate worktree and
branch using recorded evidence. Reconcile canonical paths, Git worktree
metadata, repository identity, task head and branch ref with current state.
Preserve the primary checkout and any live, active, harness-managed,
pre-existing, reused, user-managed or uncertain worktree and its associated
branches. Changing directories does not make a worktree inactive. Require
evidence the candidate is unused by this session and other users or tasks.
For example, reconcile task and session assignments to confirm all
specialists have released a workflow-created worktree and no active
workspace claims it. A clean status, name or path cannot establish
ownership or inactivity.

## Remove only eligible resources

- Recheck each candidate immediately before acting. Check linked worktree
  identity, head and branch, tracked changes, untracked and ignored files
  (for example, `git status --short --ignored --untracked-files=all`),
  locks, Git operations and signs of other use. From the candidate root,
  check index visibility with `git ls-files -v -z`. Lowercase tags
  (assume-unchanged) and `S` (skip-worktree) can hide edits from status.
  Keep the worktree on any tracked change, untracked or ignored file, lock,
  Git operation, index flag above, failed check or uncertainty. Never clear
  flags to make cleanup succeed. From a surviving checkout, remove an
  eligible worktree with `git worktree remove <path>`.
- Evaluate local branches independently. Require workflow creation evidence,
  a tip at the verified task SHA, no checkout anywhere, no association with
  a protected worktree, and ancestry of the tip in the freshly verified
  authoritative base. Keep base, default and shared branches. A verified
  squash or rebase can permit worktree removal while leaving the original
  tip outside base ancestry. Retain the branch in that case. Delete only
  with `git branch -d -- <branch>` and retain it if Git refuses.
- Verify remaining refs and worktrees after each operation or error. Report
  removals, preserved resources and reasons, and blockers per repository.
  Leave remote branches alone. Never discard files, switch other checkouts
  or force removal to make cleanup succeed.
