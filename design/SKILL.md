---
name: design
description: Choose how a software change should work across interfaces, data, and user interactions. Use for design decisions and trade-offs before task planning or for a design-only request.
---

# Design

Start from the brief, verified investigation and repository conventions.
Check any material gaps against source, tests and relevant decisions.

1. Describe the behavior from a caller's or user's perspective. Walk one
   successful example and a failure or boundary case through the system.
   For UI work, include the relevant states, interactions and accessibility.
2. Locate the smallest interface that can own the rule and hide its internal
   complexity. Identify affected callers, data ownership and invariants.
   Explain what must stay compatible during deployment and rollback.
3. Where a real choice exists, compare viable approaches against the same
   constraints. Recommend one and state what it costs. Prefer extending an
   existing boundary when it fits. Reuse an agreed design unless evidence
   invalidates it.
4. Specify observable acceptance examples and where tests can exercise them.
   Identify the uncertainty that could overturn the recommendation and how
   to resolve it. Surface product decisions to the conversation owner.

Return a concise design with the chosen behavior, affected interfaces,
trade-offs, failure handling and checks. Leave task sequencing to `plan`.
Make no edits or further delegations. For design only, stop here.
