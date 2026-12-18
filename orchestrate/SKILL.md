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
2. Inspect the relevant files, instructions, branch, HEAD and existing edits.
   Capture enough of any overlapping changes to distinguish the user's work
   from yours later. Classify by consequences, even for a one-line diff.

   | Change | Route |
   |---|---|
   | Mechanical and unambiguous, such as a typo or adding a supplied item to a display list | Use `implement` directly and run a focused check. Skip grilling, agents and artifacts unless explicitly requested. |
   | Small, local behavior change with a clear solution | Grill, then dispatch implementation and independent review. |
   | New feature, uncertain cause, multiple interacting components, consequential design choice or high risk such as access rules, persisted data or public contracts | Grill, then dispatch all five phases. |

   A new role in an access list can be high risk. Escalate when inspection
   reveals a wider impact. Honor an explicit request to run the full workflow
   within the user's endpoint.
3. Start every nontrivial change with `grill-me`. Use `grill-with-docs` instead
   only if the user requested it or asked to document interview decisions.
   Ask one question with a recommendation and wait for the answer. Resolve
   consequential choices before dispatch. Reuse a completed interview for
   the same task or honor an explicit request to skip questions. Do not
   reapprove an unchanged decision or write workflow notes by default.

## Coordinate and finish

Use [coordination](references/coordination.md) to dispatch fresh specialists
directly and manage each phase. Keep the selected route, repository path,
applicable instructions, starting state, interview doc edits, verification
expectations and exact authorizations in the brief. Resolve factual
questions directly and bring any remaining decisions to the user with
evidence and a recommendation. Resume from the affected phase with the
updated brief.

Inspect the final changes including new files, check them against the brief
and confirm fresh verification results. Run any missing checks you can.
Report what changed, important decisions, checks and outcomes, review
findings and fixes, and remaining limitations.
Identify any unavailable role or independent review. Never describe inline
work as delegated.
