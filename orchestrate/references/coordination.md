# Coordinate the specialists

Use the agreed brief as the source of scope. If a required user decision is
missing, return the concrete choice, evidence and recommendation to the main
chat. Resume with the answer. Never infer authority to commit, push, publish,
deploy or post a review from permission to implement.

## Dispatch

The full sequence is **investigator → designer → planner → implementer → reviewer**.
Apply the requested endpoint first. If the user wants the workflow through
planning, for example, run investigator, designer and planner, then return
the plan without edits. Follow that limit even for a small change.

For authorized delivery, follow the route in the brief. An explicit full
run overrides the size shortcut. Otherwise use **implementer → reviewer**
for a small local change and the full sequence for larger or risky changes. Use the named
custom roles below, selecting `agent_type` where available (including Copilot's
`task` tool). Use fresh context for each role, especially review. Leave model
and effort selection to the client. Omit per-call overrides.

| Role | Skill | Input and result |
|---|---|---|
| `investigator` | `investigate` | Trace the relevant behavior. Return source locations, tests, evidence, uncertainties and any reproduction. |
| `designer` | `design` | Use verified evidence and the brief to choose interfaces, invariants, failure behavior and acceptance examples. |
| `planner` | `plan` | Turn that design into ordered, independently checkable changes with dependencies, file ownership and tests. |
| `implementer` | `implement` | Give a bounded change, relevant evidence, constraints, owned paths and expected checks. Return changed paths and actual test outcomes. |
| `reviewer` | `pr-review` | Independently check the final change against the brief and repository standards. Return actionable findings and verification limits. |

Include repo path, applicable instructions, constraints, stop point and the
relevant acceptance criteria with each assignment. Tell specialists to work
directly and return to you. Pass concise evidence between phases. Check
consequential claims against source. Reuse matching prior work by having the
specialist verify it and fill gaps. If using `.agent/investigation.md` or
`.agent/plan.md`, check task, branch, base commit, status and current edits
before trusting it. Leave unrelated artifacts alone.

Wait for dependencies. Parallelize only independent read-only questions.
Keep one writer active at a time. Tell the implementer about other people's
edits and protect them. Reuse the implementer for related fixes. When a
small task exposes a bigger problem, stop further edits and run the missing
investigation, design and planning phases before continuing.

## Review and repair

Give a fresh reviewer the original requirements, settled decisions, exact
baseline and in-scope diff, including relevant staged, unstaged and untracked
files. Distinguish pre-existing work, including overlapping hunks. Omit the
implementer's conclusions. Request two passes in that one review, first
acceptance criteria and scope, then correctness, risk and test quality.

Verify each finding against the code. Send confirmed, in-scope defects back
to the implementer with a failing example. Rerun affected checks and have
the reviewer recheck the changed areas and their interactions. If the same
problem recurs, revisit the evidence or design before retrying. Report genuine
blockers and disputed risks with evidence. Never silently waive a failing check.

Finish when the brief is met and the final diff has been checked, or return a
specific blocker with completed work and the next decision. Include changed
paths, checks, results, review outcome, unresolved risks and any fallback used.

## If delegation is limited

- A required model failure takes precedence over every fallback below. Stop
  the affected assignment and dependent work. Preserve completed work and
  report the role, model if known, cause and pending steps to the parent or
  user. Never change roles or models, continue inline or ask the parent to
  bypass the failure.
- If nesting is blocked, return completed work, pending assignments and
  current state to the parent for direct dispatch to the same named roles.
- If a specialist is unavailable and no required model is at stake, use a
  fresh agent with the same skill, boundaries and deliverable. Disclose the
  fallback.
- If the main chat cannot delegate, follow the same skills inline, review
  the result separately and disclose that independent review was unavailable.
  Honor any explicit requirement for an independent sign-off.
