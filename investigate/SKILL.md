---
name: investigate
description: Explain how code works or diagnose a failure using source, tests and observations. Use for investigation alone or the evidence-gathering phase of a coordinated change.
---

# Investigate

If the launching prompt directly supplies an `external_phase_assignment`
object, you are the assigned specialist and the runner is the coordinator.
Follow `references/external-phase-v1.md` in the `orchestrate` skill without
starting that workflow. Do not delegate, restart intake or ask about the
workspace. Return the result JSON in place of the prose report.

1. Define the objective, scope, and expected versus observed behavior. Read applicable repository instructions and conventions before proceeding.
2. Find the relevant entry points and trace the important paths end to end. Locate application orchestration and domain decisions, external dependencies and adapters, persistence and data models, and any affected contracts or consumers. Follow success, error, and edge paths where they matter.
3. Check relevant tests, similar implementations, domain terminology and architectural decisions. For a bug, isolate the smallest safe reproduction or trace a recorded failure. Compare it to a working case and identify the first point where they diverge.
4. Try a check that could disprove the leading explanation. If the evidence fits several causes, name the observation that would distinguish them. Redact secrets from traces and examples. Investigate directly without further delegation.
5. Summarize how the system behaves today and what matters for the requested change. Cite file paths and relevant classes, functions, or other symbols. Separate confirmed findings from assumptions and open questions. Don't edit production code during investigation.

If delegated, return findings to the coordinator in your reply. Make no edits.
For a standalone investigation, report in chat unless a written handoff is requested.
For that handoff use `.agent/investigation.md` at the repository root unless directed elsewhere. Start with `task`, `branch`, `base_commit` (HEAD when investigated) and `status` (partial or complete). Before reusing or updating a file, match those fields and recheck evidence against the current worktree. If ownership is unclear or unrelated, leave it untouched and report in chat. Use these headings:

- Objective and scope
- Confirmed findings
- Current execution flows
- Relevant files and symbols
- Architectural constraints
- Relevant tests
- Risks and edge cases
- Assumptions and open questions

Include enough evidence for the next phase to proceed or resume without retracing the work. Don't paste raw tool output or complete source files. For smaller tasks, use a brief summary instead of a file. If only investigation was requested, report findings and stop.
