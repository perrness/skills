---
name: investigate
description: Use for questions about how code works, why something fails, or what evidence supports a suspected cause. Also use as an investigation phase when needed by plan or implement. Start with implement when the user asks for a fix.
---

# Investigate

1. Define the objective, scope, and expected versus observed behavior. Read applicable repository instructions and conventions before proceeding.
2. Find the relevant entry points and trace the important paths end to end. Locate application orchestration and domain decisions, external dependencies and adapters, persistence and data models, and any affected contracts or consumers. Follow success, error, and edge paths where they matter.
3. Check relevant tests, similar implementations, and architectural decisions. For a bug, reproduce it when safe and practical or trace the evidence from symptom to cause. Check what would disprove the suspected cause; don't treat correlation as confirmation.
4. Delegate narrow, read-only questions only when parallel work adds value. If delegated, investigate directly and return evidence without further delegation. Check consequential claims against source, tests, or other direct evidence.
5. Summarize how the system behaves today and what matters for the requested change. Cite file paths and relevant classes, functions, or other symbols. Separate confirmed findings from assumptions and open questions. Don't edit production code during investigation.

For substantial work where writing is allowed, use `.agent/investigation.md` at the repository root. Start with `task`, `branch`, `base_commit` (HEAD when investigated) and `status` (partial or complete). Before reusing or updating a file, confirm task ownership and recheck evidence against the current worktree. If ownership is unclear or unrelated, leave it untouched and report in chat. Use these headings:

- Objective and scope
- Confirmed findings
- Current execution flows
- Relevant files and symbols
- Architectural constraints
- Relevant tests
- Risks and edge cases
- Assumptions and open questions

Include enough evidence for the next phase to proceed or resume without retracing the work. Don't paste raw tool output or complete source files. For smaller tasks, use a brief summary instead of a file. If only investigation was requested, report findings and stop.
