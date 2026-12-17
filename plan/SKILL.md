---
name: plan
description: Turn verified repository findings and requirements into a pragmatic implementation and verification plan. Use for plan-only requests, moderate changes spanning components, or complex changes with design, compatibility, migration, or operational risks. Skip a separate plan for routine, low-risk edits.
---

# Plan

1. Use the existing investigation context and read `.agent/investigation.md` if present. Verify that findings material to the plan still match the code and requirements. Fill important gaps without repeating the investigation.
2. Choose the simplest approach that meets the requirements and fits existing architecture and conventions. Consider alternatives only where trade-offs matter; explain why the chosen approach wins. Avoid speculative abstractions and unrelated refactoring.
3. Turn the approach into ordered steps. Identify affected files, components, interfaces, and dependencies. Address error handling, edge cases, backward compatibility, migrations, rollout, and operational impact where relevant.
4. Define observable acceptance criteria and map them to appropriate tests and other verification. Identify risks, unresolved decisions, and any approval needed before execution. Use a built-in subagent for independent design evaluation when it would help; validate its recommendations against the evidence.

For substantial tasks, write the distilled plan to `.agent/plan.md` at the repository root using these headings:

- Objective
- Proposed approach
- Design decisions and trade-offs
- Implementation steps
- Expected changes
- Testing and verification strategy
- Risks and open questions
- Acceptance criteria

For smaller tasks, keep the plan in context or report it briefly. Do not implement during this phase. If the user asked for planning only, present the plan and stop. If implementation is already authorized, move to that phase without redundant approval unless a significant unresolved decision or required approval remains.
