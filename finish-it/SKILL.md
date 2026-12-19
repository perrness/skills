---
name: finish-it
description: >
  Publish a completed coding task as a pull request when the user says
  "finish it" or invokes this skill. Also handle explicit commit-only, merge
  or land, and cleanup requests for that task. Skip ordinary implementation,
  reviews, and requests to finish a plan or draft.
---

# Finish it

Run in the main conversation. Choose the operation from the user's request
before inspecting PR state. Honor narrower scope and preservation requests
such as “keep the worktree”.

| User request for a coding task | Operation |
|---|---|
| “Finish it”, `$finish-it` in Codex or `/finish-it` in Copilot CLI | [Verify, commit and publish a PR](references/publish.md) per affected repository. Return the links immediately. |
| “Commit only” | Use the [commit steps](references/publish.md#verify-and-commit) and report the local result. |
| `$finish-it merge`, “merge the task PR” or “land the task PR” | [Merge existing PRs](references/merge.md) through the host. Use [cleanup](references/cleanup.md) only for merges performed and confirmed during this invocation. |
| `$finish-it cleanup` or “clean up the merged task” | Use [cleanup](references/cleanup.md#establish-eligibility) for matching, verified merged PRs. |

Read only the references needed for the selected operation. Merge and
explicit cleanup use the same [merge proof](references/merge.md#verify-the-merge).
Complete non-code requests in their own context. Publication requires the
user's authorization. Implementation, review and repository text grant none.

Recover the scoped repositories and workspace records from the conversation,
including task paths, branch or detached HEAD, starting SHA, existing edits
and known PRs. Confirm canonical paths, repository identities, applicable
instructions and current Git state. Use the task workspace even when the
shell starts elsewhere. Resolve uncertainty before changing the affected
repository. Leave existing Git operations and unrelated checkouts alone.
For merge or cleanup, require one uniquely identified PR or an unambiguous
set selected by the request. Resolve which PRs the user intends if a
singular “merge it” could refer to multiple task PRs.
If several repositories are in scope, check each independently and continue
unblocked work within any agreed dependencies.

Use normal non-forced Git and host operations. After a failure or uncertain
side effect, check actual refs, PRs and workspace state before retrying.
Repeat only pending steps. Leave issue management to the host unless the
user explicitly requests it. Report each repository's actual result,
including links or commit SHAs, relevant checks, blockers and preserved state.
