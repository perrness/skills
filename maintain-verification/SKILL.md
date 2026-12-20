---
name: maintain-verification
description: Check existing project verification recipes for drift against current user journeys and repair approved recipe changes with evidence.
---

# Maintain verification

1. Identify the exact checkout and recipe in use, including its feature map,
   local overrides, companion instructions and helpers. Default to the whole map.
   For a changed area, trace affected journeys and any shared setup, selectors
   or helpers that could affect other IDs. Check applicable instructions and
   resolve paths inside the selected checkout or explicitly chosen recipe and
   evidence locations. Report any inaccessible or ambiguous inputs as gaps.
2. Compare registered UI routes, API endpoints and CLI entry points with the
   existing journeys. Trace commands through their registrations and wrappers,
   and selectors through the rendered surface or its source. Compare expected
   observations with the supported behavior in tests and project guidance.
   Report added, moved, removed and untested journeys and cite evidence for
   outdated commands, broken selectors, missing preconditions and missing or
   stale proof. Preserve a journey's ID when the same user goal and behavior
   survive a route, flag or selector change. Give new behavior a new ID.
3. Default to source inspection and existing evidence with no writes. Label
   source-only findings and proposed commands. Before an authorized live check,
   inspect the command, indirect setup and effects, use isolated run-owned
   resources, confirm readiness and follow `verify` for the exact observations
   and cleanup. Record missing setup as blocked for the affected journeys.
   Record a fresh mismatch as a failed live check. To attribute a failure,
   compare the original invocation with the current supported entry point
   under the same expected observation. Classify recipe drift when that
   observation holds through the supported entry point. Report a product
   regression when a supported journey in a ready environment violates an
   established expectation. Leave the cause open when evidence is insufficient.
   Never suppress a failing assertion, loosen an expected result or count an
   exit code alone as proof.
4. Return findings and gaps by journey, with scope, source citations, observed
   results and the smallest proposed remedy. Route product bugs separately
   and keep their expectations intact. Use the `project-audit` version 1
   contract when an audit JSON report is requested. Use stable finding IDs
   such as `feature-coverage.<journey>-route` and `runtime-verification.<journey>-setup`.
   Use `verify` run-v1 for retained live evidence and distinguish blocked or
   unobserved journeys from failed and passed checks. Keep version 1 feature
   maps and run records in their existing formats.
5. For an explicit repair request, identify the allowed files and show a
   minimal patch to the current recipe or helper. Resolve any scope or
   ownership uncertainty before editing. Before changing any recipe or helper,
   record the existing expectation and invocation for each affected journey.
   Reuse live evidence only if `verify` confirms it is fresh and matches the
   scoped inputs, expectation and invocation. Otherwise capture the original
   outcome with `verify` before editing when authorized and practical. Report
   any unavailable pre-edit outcome as an evidence gap. Preserve hand edits,
   local overrides, unaffected journeys and the `create-verification` contract.
   Check the map, companion prose and shared checks for consistency. Use targeted
   edits when generated output would conflict with local changes. For project
   files, hand the approved paths, evidence and rerun criteria to `orchestrate`
   under the selected project profile and endpoint. Edit a personal recipe only
   in its approved local location. When delegated, stay in the assigned phase
   and return to the coordinator. Keep commits and publication under the
   existing workflow. Retain the original evidence and rerun all affected
   journeys after the final edit with separate run records. Report anything
   blocked or still failing. On unchanged inputs, return any remaining findings
   and leave existing files untouched.

Adapted from [Lauren Tan's pstack maintain-verification-skill](https://github.com/cursor/plugins/tree/main/pstack/skills/maintain-verification-skill).
