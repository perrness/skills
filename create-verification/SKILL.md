---
name: create-verification
description: Teach a fresh Codex or Copilot session how to exercise a project's UI, API or CLI by generating a scoped verification skill and feature index.
---

# Create project verification

1. From the selected project checkout, read the applicable instructions,
   manifests, CI workflows, setup documentation and existing tests. Locate the
   main user-facing UI, API or CLI for the requested journeys and the drivers
   already used with it. Prefer those tools, including existing browser tests,
   HTTP clients and CLI checks. Cite the local files that support the choices
   and record gaps in the proposed setup.
2. Preview the detected surface, drivers, prerequisites, build, data, start,
   readiness and cleanup. Trace commands through wrappers to identify writes,
   network requirements and external resources. Include the destination and
   any conflicts. For an app with multiple surfaces, choose the one the user
   wants to exercise first. See the [UI recipe](references/ui-recipe.md) for
   a browser example. For an API journey, record the HTTP method, endpoint,
   expected status and response fields and an observable side effect when
   relevant. For a CLI journey, record public command arguments, exit status,
   output and any observable effects.
3. Map up to five important journeys, including a failure path with an expected
   safe outcome. Preserve stable IDs when revising the same journeys. Record the
   goal, starting conditions, interactions, observable outcome, named checks
   and evidence paths relative to the run directory. Use a slug for each named
   check and represent its command as an argument array with a checkout-relative
   working directory. Start every journey as `unverified`. The
   [version 1 contract](references/feature-map-v1.md) defines the fields.
   The [notes example](fixtures/features.json) shows a complete map.
4. Store the proposed map in the agreed local scratch space outside the generic
   skills checkout. Preview using the [Python helper](scripts/generate.py) from
   this skill's directory. The helper reads the explicit map and plans writes.
   It never runs the listed commands. Choose personal storage outside the work
   repo or use `--team` for the project's `.agents/skills` only when explicitly
   authorized. Wait for approval of the proposed content and destination before
   applying. Preserve any existing differing recipe and show the conflict.

   ```sh
   python3 scripts/generate.py /path/to/reviewed-features.json --repo /path/to/project
   ```

   Append `--apply` to create the previewed `verify-<project>/SKILL.md` and
   `features.json`. For personal storage, the default is `~/.agents/skills`.
   Use `--skills-dir` to select a different client-recognized directory.
5. With authorization for the app setup and its side effects, demonstrate one
   complete journey. Use a run directory outside the generated skill, synthetic
   data and isolated local resources, such as a disposable database and a
   run-owned port if needed. Record process IDs, paths and other handles as they
   are created. Confirm readiness at the app surface before interacting. Check
   the actual visible result and retain redacted logs, screenshots or response
   evidence. Run the recorded cleanup on success or failure for only the
   resources created by this run. Keep evidence and report observed results,
   cleanup outcomes and blockers. Leave unexecuted journeys unverified.

Adapted from [Lauren Tan's pstack create-verification-skill](https://github.com/cursor/plugins/tree/main/pstack/skills/create-verification-skill).
