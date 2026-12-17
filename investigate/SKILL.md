---
name: investigate
description: Trace how an existing system works and establish the evidence for a change before designing or editing it. Use for root-cause analysis, understanding unfamiliar code paths, or preparing a moderate, uncertain, or high-risk feature or fix. Do not use for a straightforward, well-understood edit.
---

# Investigate

1. Define the objective, scope, and expected versus observed behavior. Read applicable repository instructions and conventions before proceeding.
2. Find the relevant entry points and trace the important paths end to end. Locate application orchestration and domain decisions, external dependencies and adapters, persistence and data models, and any affected contracts or consumers. Follow success, error, and edge paths where they matter.
3. Check relevant tests, similar implementations, and architectural decisions. For a bug, reproduce it when safe and practical or trace the evidence from symptom to cause. Check what would disprove the suspected cause; don't treat correlation as confirmation.
4. When independent questions can be answered in parallel, give built-in subagents narrow, read-only scopes. Consolidate their findings and check consequential claims against source, tests, or other direct evidence.
5. Summarize how the system behaves today and what matters for the requested change. Cite file paths and relevant classes, functions, or other symbols. Separate confirmed findings from assumptions and open questions. Don't edit production code during investigation.

Scale the work to uncertainty and risk. For a substantial task, write distilled findings to `.agent/investigation.md` at the repository root using these headings:

- Objective and scope
- Confirmed findings
- Current execution flows
- Relevant files and symbols
- Architectural constraints
- Relevant tests
- Risks and edge cases
- Assumptions and open questions

Include enough evidence for the next phase to proceed or resume without retracing the work. Don't paste raw tool output or complete source files. For smaller tasks, use a brief summary instead of a file. If only investigation was requested, report findings and stop.
