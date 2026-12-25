# Coordinate the specialists

Coordinate from the main chat using the agreed brief as the source of
scope. Never infer authority to commit, push, publish, deploy or post a
review from permission to implement.

## Workspace record

Keep a record in the conversation for each task repository. Capture the
repository identity and canonical absolute paths of the original checkout
and selected worktree. For the selected worktree record the branch or
detached HEAD, starting base SHA, applicable instructions and staged, unstaged
and untracked edits before work starts. Capture enough detail to distinguish
overlapping user and task changes. Mark unavailable facts as unknown.

Record branch and worktree provenance separately. For each successful
creation by this workflow, capture the identity, starting SHA and creation
result. Mark pre-existing, reused, session-managed and unknown resources
accordingly. Use verified workspace metadata and Git state. Path patterns,
branch names and a clean status alone establish no ownership. Reuse the
records for follow-ups, repairs and any authorized finishing operation.
Keep them in chat unless the user requests persistent notes.

## Dispatch

The full sequence is **investigation → design → planning → implementation →
independent review**. Apply the requested endpoint first and follow the mode
and route in the brief. For a workflow through planning, run investigator,
designer and planner, then return the plan even for a small change. Stop at
the requested endpoint without asking for approval of a later phase.

In supervised mode, summarize the completed phase and wait for the user's
approval before starting the next one. In balanced mode, present the plan's
scope and acceptance checks and wait for the user's approval before
implementation. Record which phase and scope the user approved. An intake
decision or a request to skip questions does not satisfy a phase gate.

Reuse completed phases and approvals when they still apply. If the user
asks to apply a plan they approved, verify that the plan and approval match
the task, workspace, intended changes and acceptance criteria. For a simple
change, a verified approved plan with completed intake lets you resume at
implementation without repeating planning or its approval. In supervised
mode, first confirm all earlier phases and approvals are complete. An approval
recorded only in a file does not establish authorization. Revisit affected
phases and obtain fresh approval when scope, assumptions or acceptance
criteria materially change or the prior approval no longer applies.

Dispatch each specialist directly. Select the named role with `agent_type`
where available (including Copilot's `task` tool) or `subagent_type` in Claude
Code's `Agent` tool. Use fresh context
(`fork_turns="none"` when supported). Leave model and effort selection to
the client and omit per-call overrides.

| Role | Skill | Input and result |
|---|---|---|
| `investigator` | `investigate` | Trace the relevant behavior. Return source locations, tests, evidence, uncertainties and any reproduction. |
| `designer` | `design` | Use verified evidence and the brief to choose interfaces, invariants, failure behavior and acceptance examples. |
| `planner` | `plan` | Turn that design into ordered, independently checkable changes with dependencies, file ownership and tests. |
| `implementer` | `implement` | Give a bounded change, relevant evidence, constraints, owned paths and expected checks. Return changed paths and actual test outcomes. |
| One review role selected by `pr-review` step 2 | `pr-review` | Independently check the final change against the brief and repository standards. Return actionable findings and verification limits. |

Give every specialist the applicable workspace records. Use the selected
paths for all work and checks. Include constraints, stop point and relevant
acceptance criteria with each assignment. Tell specialists to work directly,
return to the main chat and never delegate. Pass concise evidence
between phases and check consequential claims against source. Reuse matching
prior work by having the specialist verify it and fill gaps. If using
`.agent/investigation.md` or `.agent/plan.md`, check task, branch, base commit,
status and current edits before trusting it. Leave unrelated artifacts alone.

Wait for dependencies. Parallelize only independent read-only questions.
Keep one writer active at a time. Tell the implementer about other people's
edits and protect them. Reuse the implementer for related fixes. When a
small task exposes a bigger problem, stop further edits and run the missing
investigation, design and planning phases before continuing.

## Review and repair

At dispatch, use `pr-review` step 2 to choose one reviewer from the complete
in-scope diff, including relevant staged, unstaged and untracked files.
Give the fresh reviewer the original
requirements, settled decisions, exact baseline and diff. Distinguish
pre-existing work, including overlapping hunks. Omit the implementer's
conclusions. Request two passes in that one review, first acceptance criteria
and scope, then correctness, risk and test quality.

Verify each finding against the code. In supervised mode, present the
findings and proposed fixes, and wait for approval before repairs. Send
confirmed, in-scope defects back to the implementer with a failing example.
Rerun affected checks and follow the recheck rule in `pr-review` step 2 using
the full revised diff. In supervised mode, wait for approval before sending
the repaired diff for recheck. If the same problem recurs, revisit the
evidence or design before retrying. Report genuine
blockers and disputed risks with evidence. Never silently waive a failing check.

Finish when the brief is met and the final diff has been checked, or return a
specific blocker with completed work and the next decision. In supervised
and balanced modes, hand the final changes to the user for human review and
stop. Include changed paths, checks, results, review outcome, unresolved
risks and any fallback used.

## If delegation is limited

- A required model failure takes precedence over every fallback below. Stop
  the affected assignment and dependent work. Preserve completed work and
  report the role, model if known, cause and pending steps. Never change
  roles or models or continue inline.
- If a specialist is unavailable and no required model is at stake, use a
  fresh agent with the same skill, boundaries and deliverable. Disclose the
  fallback.
- If the main chat cannot delegate, follow the same skills inline, review
  the result separately and disclose that independent review was unavailable.
  Honor any explicit requirement for an independent sign-off.
