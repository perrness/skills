# Publish the task

For publication, check known task commit, feature ref and PR state before
creating a branch or commit. Recover those identities from the conversation,
Git and host as needed. If an earlier attempt already committed or pushed
the exact task, reuse that SHA and ref and resume at the pending step. If the
matching PR already merged, report its link and state and preserve local
resources. If it closed unmerged, report its link and require direction
before reopening or replacing it.

Record verified task SHAs, base and head repositories and refs, and PR
links in the conversation as each repository progresses. Include verified
partial state and blockers if any step fails.

## Verify and commit

1. Check the acceptance criteria and refresh missing or stale checks.
   Inspect the task's staged, unstaged and untracked changes against the
   starting state. Resolve any overlap with existing work before touching
   the index. If unrelated edits could affect verification, test an
   isolated copy of the exact task snapshot.
2. When a commit is needed, reuse a verified task feature branch where
   suitable. If HEAD is detached or on the base, default or a shared branch,
   create a fresh feature branch at the verified HEAD in the selected
   workspace. Keep the original branch ref and all other checkouts untouched.
   Record the successful creation and identity in the conversation.
3. Stage only task paths or hunks. Inspect the exact commit candidate and
   preserve unrelated staged, unstaged and untracked changes, including
   overlapping changes in the same file. Check the candidate independently
   of pre-existing staged work. Stop on a failed required check or if
   isolation is uncertain. Commit using repository conventions. Reuse
   verified existing task commits, skip an empty commit and inspect the
   final task SHA and remaining local changes.

For “commit only”, stop here and report the commit and checks.

## Publish a feature ref and PR

1. Identify the intended base repository and branch from the task, existing
   PR evidence and host metadata. Use the host's default branch for a new
   PR unless the task specifies another base. Confirm fetch and push URLs
   and remote ownership, including fork head and upstream base identities.
   Fetch the authoritative base ref and record its SHA in the same
   checkout. Inspect **all** outgoing commits and the full PR diff against
   that base, including history inherited from a local base. Publish only
   when the exact outgoing head and changes belong to the task. If needed,
   verify the final outgoing snapshot independently of unrelated local edits.
2. Check the host for a matching task PR across states. Verify base
   repository and ref, head repository and ref, and exact head SHA. An open
   PR on an earlier task SHA can be updated when its identity, earlier SHA
   and task-owned fast-forward are established. Recheck those facts before
   pushing. Reuse an exact open PR without a redundant mutation. Handle
   merged or closed matches as above. Resolve ambiguous matches, unrelated
   branch occupants and unintended issue closures before publishing.
3. Reuse the verified remote feature ref when available. Otherwise choose a
   unique unused feature ref. An already committed detached HEAD can publish
   directly by SHA without creating a local branch or commit. If a push is
   needed, push only that SHA (for example, `git push --no-follow-tags --recurse-submodules=no
   <head-remote> <task-sha>:refs/heads/<feature>`).
   Keep base and default refs untouched. Verify the remote feature tip and
   use the host to open or update one PR for that repository. Confirm the
   resulting PR identities and exact head again from host state. Recheck
   the ref and matching PR after rejection, timeouts or uncertain responses
   before retrying. If the host or PR creation is blocked, report any commits
   or push that succeeded and the remaining blocker.
4. Return PR links and per-repository outcomes as soon as publication is
   confirmed or blocked. End the operation there. Leave merging, polling
   checks, manual issue actions and task cleanup out of publication.
