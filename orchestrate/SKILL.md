---
name: orchestrate
description: Coordinate a software change from a grilling session through specialist subagents and independent review. Use for nontrivial implementation requests or an explicit end-to-end workflow.
---

# Orchestrate

The main chat uses the selected session model and reasoning effort to lead
the workflow. It owns the interview, brief, specialist dispatch, decisions,
verification and final answer. A delegated specialist follows only its
assigned phase and returns to the main chat. Keep coordination in the main
chat even if the retired `orchestrator` role is still installed.

## Intake in the main chat

1. Determine the endpoint before choosing a route. For a standalone interview,
   investigation, design, plan or review, use only that skill and stop. For a
   workflow ending at investigation, design or planning, grill first and run
   the full sequence only through that phase, even for a small change. No
   implementation is authorized by a plan or approval recorded on disk alone.
2. For a new change, honor the workspace already selected by the user or
   session harness. Reuse a session worktree (for example from
   `codex --worktree` or `copilot --worktree`) even if the harness reused an
   existing path. Avoid creating another worktree inside that workflow.
   A current directory alone gives no evidence of a prior workspace choice.
   If no workspace was selected, ask this first, using the current branch
   name or indicating a detached HEAD.

   > Should I work here on `<current-branch>` or create a separate worktree
   > on a new branch from `main`?

   Wait for the answer before the interview, Git changes, edits or specialist
   dispatch. Reuse the chosen workspace for follow-ups and repairs. Skip the
   question for read-only requests. If the user explicitly skips all questions
   without choosing a workspace, stay in the current checkout.

   - **Current checkout** — work in place on the existing branch or HEAD.
   - **New worktree** — create it from local `main` with
     `git worktree add -b <new-branch> <new-path> refs/heads/main`.
     Leave the original checkout untouched and resolve setup failures
     before editing.
3. For each task repository, record workspace identity, applicable instructions
   and existing edits using the [workspace record](references/coordination.md#workspace-record).
   Classify by consequences, even for a one-line diff.

   | Change | Route |
   |---|---|
   | Mechanical and unambiguous, such as a typo or adding a supplied item to a display list | Use `implement` directly and run a focused check. Skip grilling, agents and artifacts unless explicitly requested. |
   | Small, local behavior change with a clear solution | Grill, then dispatch implementation and independent review. |
   | New feature, uncertain cause, multiple interacting components, consequential design choice or high risk such as access rules, persisted data or public contracts | Grill, then dispatch all five phases. |

   A new role in an access list can be high risk. Escalate when inspection
   reveals a wider impact. Honor an explicit request to run the full workflow
   within the user's endpoint.
4. For nontrivial changes, run `grill-me` after workspace selection.
   Use `grill-with-docs` only if the user requested it or asked to document
   interview decisions.
   Ask one question with a recommendation and wait for the answer. Resolve
   consequential choices before dispatch. Reuse a completed interview for
   the same task or honor an explicit request to skip questions. Do not
   reapprove an unchanged decision or write workflow notes by default.

## Coordinate and finish

Use [coordination](references/coordination.md) to dispatch fresh specialists
directly and manage each phase. Keep the selected route, workspace records,
interview doc edits, verification expectations and exact authorizations in
the brief. Resolve factual questions directly and bring any remaining
decisions to the user with evidence and a recommendation. Resume from the
affected phase with the updated brief.

Inspect the final changes including new files, check them against the brief
and check verification freshness with `verify`. Compare the checkout, revision
and local changes against the intended final inputs and confirm the exact
acceptance cases in the evidence. Run missing or stale checks within the
current phase and authorization, or report the gap. Preserve independent review.
For changes, report the worktree path and branch. Summarize what changed,
important decisions, checks and outcomes, review findings and fixes, and
remaining limitations.
Identify any unavailable role or independent review. Never describe inline
work as delegated.
