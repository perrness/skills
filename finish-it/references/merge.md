# Merge an existing task PR

Identify the existing PR for each scoped repository. Confirm the PR number,
base repository and ref, head repository and ref, and exact expected task
SHA from the conversation and host. Require evidence that this is the
authorized task head. A matching branch name or approval alone is
insufficient. Resolve a changed head or ambiguous match before proceeding.

For an open PR, use the host's normal protected merge path with the expected
head SHA pinned, for example `gh pr merge <number> --repo <owner/repo>
--match-head-commit <task-sha>`. Respect required checks, approvals, merge
strategy and queues. Use an operation that enforces the pinned head at
submission. If the host cannot pin it or protection blocks submission,
report the blocker. Leave base refs, task branches and checkouts alone.
Report a queued or pending result and preserve local resources.

## Verify the merge

Match the host's merged PR record to the same base and head identities and
the expected task SHA at merge time. Require the host's resulting integrated
commit SHA, including for a squash or rebase. Freshly fetch the authoritative
base ref from its verified repository, record its SHA in that checkout and
verify the resulting commit is reachable from it with
`git merge-base --is-ancestor <result-sha> <fetched-base-sha>`. Require both
the host record and Git proof. Failed fetch, missing evidence, or an
unmerged or uncertain state blocks cleanup.

For automatic cleanup also require evidence that the pinned merge performed
by this invocation completed and produced that result. A state change
after a timeout or queue submission alone cannot establish who merged it.
If a teammate merged it, it already was merged, it completes later from
the queue or attribution is uncertain, report the verified state and defer
cleanup to an explicit request. Use [cleanup](cleanup.md) only when the
operation and proof permit it. Report the PR and verified result or the
pending state or blocker for each repository.
