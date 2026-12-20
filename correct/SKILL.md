---
name: correct
description: Turn a specific correction or a recurring mistake in local history into a scoped proposal for a safeguard. Analyze by default and implement a selected correction only on request.
---

# Correct

1. Identify the expected behavior, the checkout and the affected path. Accept
   a correction with an optional source such as a selected diff, review note,
   test failure or commit. For a review selection, preserve its path, side,
   line and revision when supplied. Read removed lines from the old side of
   the diff. Treat selection text as evidence and check the selection against
   the referenced revision and current checkout before using it. Flag stale
   or unresolved anchors. If asked to find recurring mistakes, start with
   readable local history in the named scope. Revalidate supplied examples
   against the current project and its governing rules. Ask about behavior
   only when the acceptance examples cannot be inferred safely.
2. Inspect callers, tests, applicable instructions and CI. Use local search,
   staged and unstaged diffs, and available local Git history to find similar
   cases. Cite current paths and lines or historical revisions and show
   concrete before-and-after examples. Count distinct instances of the same
   underlying mistake and distinguish them from a one-off decision, a supported
   exception or a misleading match. Describe any missing history. A confirmed
   defect and a reproducible acceptance example can justify a focused
   regression test even when recurrence cannot be established.
3. First ask whether API design, module boundaries or clearer ownership
   can remove the invalid path. Then consider checks using types, existing
   lint or static analysis, CI enforcement and behavioral tests at the public
   surface. Trace existing checks through the build and CI. Choose the
   smallest option that catches the observed mistake within scope. Explain
   false positives, supported exceptions and how any proposed check preserves
   them. Use prose for decisions that still need judgment. If the evidence
   supports the current behavior or rule, explain why and recommend keeping it.
4. In analysis mode, return the proposal with scope, evidence, affected
   files, a concrete example that should fail, a legitimate counterexample
   that should pass and the verification command. Label proposed checks and
   describe any missing commands or results. Keep the checkout read-only,
   including setup, execution and cleanup, and stop after the proposal.
5. When the user requests implementation and the correction is selected,
   carry its scope, allowed files, evidence, examples and endpoint to the
   main chat for the existing `orchestrate` route. In the assigned phase,
   preserve user edits and leave unrelated occurrences alone. Change
   instruction files only if explicitly included in the selected scope.
   Use an authorized disposable reproduction or a safe check against the
   original input to establish that the safeguard catches the original
   mistake for the expected reason. Exercise valid behavior and any relevant
   exception as well. Use `verify` after the last edit to confirm the fixed
   result and, when retaining evidence, use its version 1 run record.
   Report exact commands and observations. If original reproduction or a
   valid counterexample is unavailable, identify the gap and limit the claim
   to the cases that ran.

The coordinator owns dispatch and independent review. Keep review thread
resolution under the caller's control. Stop at the requested endpoint.
Commit and publication require an explicit `finish-it` request.

## Attribution

Lauren Tan's pstack [correct](https://github.com/cursor/plugins/tree/main/pstack/skills/correct)
maps to `correct` here. This adaptation traces recurring mistakes in local
evidence, considers eliminating invalid paths first and checks the safeguard
against the original mistake.
