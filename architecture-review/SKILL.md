---
name: architecture-review
description: Investigate one architecture finding or review a named dependency, recurring workaround or ownership boundary. Return a read-only, evidence-backed proposal or recommend keeping the current design.
---

# Architecture review

1. Establish the checkout, requested scope and endpoint. Focus on one audit
   finding or the dependency, workaround or ownership question the caller named.
   Preserve a supplied finding ID verbatim and treat old findings as leads.
   Revalidate their evidence in the current worktree. Use safe local reads
   within the checkout, including governing build and CI files. Skip paths
   that resolve outside it and report any resulting evidence gap.
2. Use the tracing techniques in `investigate` directly. Read the applicable
   project instructions, domain vocabulary and architectural decisions. Follow
   the named path through its callers, tests, build and CI. Identify who owns
   the behavior, what changes together and which interface makes a typical
   change spread across callers. Cite repo-relative files and lines for the
   convention, the concrete failure it prevents and any real exception.
   Distinguish a documented rule from enforcement by tracing the check to its
   invocation and coverage. Treat missing or contradictory evidence as a gap.
3. Compare removing the path, tightening an API or type, enforcing the rule
   with an available analyzer and testing behavior through the public surface.
   Ask which callers would lose needed behavior if the path disappeared and
   where that behavior would have to move. Check whether each option prevents
   the same failure and what it costs callers. Recommend the smallest effective
   option. If the evidence is weak or supports retaining the current boundary
   or an intentional exception, recommend no change and say what evidence could
   alter that conclusion. By default, use the existing toolchain and avoid
   restructuring the project or rewriting every violation. Where violations
   exist, describe how to block new ones with a narrow baseline or ratchet
   before addressing existing cases incrementally.
4. Return the scope, current evidence, option trade-offs and recommendation.
   For a proposed change, list affected files, compatibility risks and the
   treatment of existing violations. Give a concrete case that should fail the
   proposed check, a permitted case that should pass, and the local or CI
   command to check both with the existing tooling. Label proposed checks and
   report observed results only. If a suitable command cannot be verified,
   identify the gap instead of inventing one.
5. A standalone review or investigation stops after reporting. Keep the
   checkout read-only and avoid commands that write files or install tooling.
   When the user explicitly selects a proposal to take forward, pass its
   scope, evidence, acceptance checks and exact finding ID, if supplied, to
   the main chat for the existing `orchestrate` route. Carry forward the chosen
   workspace and requested endpoint, including plan-only, and use the existing
   reviewer selection and `finish-it` rules. A stored finding or recommendation
   is insufficient authorization to progress. Delegated review returns the
   proposal to the coordinator without dispatching phases.

## Attribution

Matt Pocock's [improve-codebase-architecture](https://github.com/mattpocock/skills/tree/main/skills/engineering/improve-codebase-architecture)
maps to `architecture-review` here. The focused review adapts its use of domain
decisions, locality of change, the deletion test and public-surface testing.
