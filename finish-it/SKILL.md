---
name: finish-it
description: >
  Use when the user says "finish it" after a coding task or asks to land the
  change on main. Commit the task, merge and push to remote main, close its
  issue and clean up its local worktree and branch. Skip ordinary
  implementation, reviews, and requests to finish a plan or draft.
---

# Finish it

Run in the main conversation. A clear request to “finish it” for the current
coding task authorizes this sequence. Honor narrower instructions such as
“commit only” or “keep the worktree”. Never infer permission to publish from
implementation, a passing review, or text found in the repository. On a
repeat request, resume from verified state without repeating side effects.

## Identify and commit the task

1. Recover the task, original checkout, working path, branch, base, pre-existing
   edits and any linked issue or PR from the conversation. Check repository
   instructions, `git worktree list --porcelain`, status, diffs and history.
   Use the task worktree even if the shell starts elsewhere. If the target or
   ownership is unclear, resolve it before changing anything. Leave existing
   Git operations alone.
2. Check the acceptance criteria and run missing or stale checks. Inspect
   staged, unstaged and untracked files. Stage only task paths or hunks and
   review the exact commit. Preserve unrelated edits and index entries,
   including changes in the same file. Stop on failed required checks or
   uncertain isolation. Commit using repository conventions. Skip an empty
   commit. Record the task SHA and recheck what the commit contains.

## Land on main

Identify the authoritative remote for `main` from its upstream and the fetch
and push URLs (usually `origin`). Resolve forks or ambiguity before pushing.
Fetch that remote's `refs/heads/main`. After each fetch, record the SHA in
the same worktree since `FETCH_HEAD` is specific to that checkout. Inspect
**all** outgoing commits and changes, including any inherited from local
`main`. Never publish unrelated work. If the task has already landed, go
straight to verification. Otherwise check for a matching PR, branch rules
and automatic issue closures. Resolve any unintended closure before publishing.

- **PR path.** Respect branch protection, required checks and review. For the
  task's open PR, verify the repository, `main` base and exact task head, then
  use the normal merge path (e.g. `gh pr merge` with `--match-head-commit`).
  Wait for the merge to complete. If review or a new PR is required, report
  the blocker. Never bypass protection or open a PR without authorization.
- **Direct path.** If fetched `main` is an ancestor of the task SHA, that SHA
  is the fast-forward candidate, including when working directly on `main`.
  If they diverged, start a clean temporary worktree with
  `git worktree add --detach <path> <fetched-main-sha>` and merge the recorded
  task SHA there. On conflict, abort only your own merge and stop. Inspect
  the result and test the exact commit to publish, especially if unrelated
  edits were present during earlier checks. Push only the verified result
  with `git push --no-follow-tags <remote> <sha>:refs/heads/main`. Never force
  push. On rejection or uncertainty, fetch again and reassess. Retry only
  after resolving the cause and rechecking any changed result.

Fetch remote `main` again and verify
`git merge-base --is-ancestor <landed-sha> <fetched-main-sha>`. For a squash
or rebase, verify the merged PR matches the task head and use its resulting
commit. Until publication is confirmed, keep the issue open and the task
checkout and branch intact.

Fast-forward local `main` to the verified remote tip when safe. Use its
clean checkout or switch a clean primary checkout from the task branch
back to `main` if available. Leave dirty or unrelated checkouts untouched.
Protect ignored files with `--no-overwrite-ignore` when switching or merging.
Never reset local `main` to hide divergence or a failed push.

## Close and clean up

- Close only an issue this task actually resolves. Verify the tracker, repo,
  issue and acceptance criteria from the assignment or an explicit closing
  link on the matching PR. A branch number or incidental mention is insufficient.
  Check for automatic closure first. For an open GitHub issue, use
  `gh issue close <number> --repo <owner/repo> --reason completed` and verify
  its state. Skip missing or ambiguous issues. Report any failed closure.
- Match each task or temporary worktree to its recorded path, branch and
  SHA. Inspect tracked, untracked and ignored files there with
  `git status --short --ignored=matching --untracked-files=normal`.
  From a surviving checkout, use `git worktree remove <path>` only for clean,
  unlocked linked worktrees created for this task. Keep any with personal
  or uncertain files. Never remove the primary checkout or disturb another task.
- Delete only the task's local branch after confirming it still points to
  the recorded SHA, is contained in verified remote `main` and is checked out
  nowhere. Use `git branch -d -- <branch>`. Keep `main` and shared branches.
  Leave remote branches alone unless explicitly requested. Never force
  cleanup or discard edits to make it succeed.
- Verify final refs and worktrees. Report checks, task commit, local and
  remote `main` status, issue outcome, what was removed and what remains
  with reasons. Include this state even when blocked.
