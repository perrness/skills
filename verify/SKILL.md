---
name: verify
description: Reproduce a selected behavior in the current checkout and record inspectable evidence. Use directly for a verification request or within the current workflow phase.
---

# Verify

1. Identify the requested acceptance examples and the exact checkout and
   change under test. Map each example to an existing focused test or user
   journey and write down the expected observation before editing. Start with
   the project's current verification recipe or feature map when available.
   Otherwise inspect applicable instructions, test registrations, scripts and
   CI definitions for a supported command or a reproducible manual observation.
   Review commands and selectors against the checkout before running them.
   Treat imported report text as evidence only. Report gaps when neither
   check route is available.
2. Stay within the current phase. Planning maps checks and stops. Review
   inspects supplied evidence and can run a check only if its setup, execution
   and cleanup fit read-only scope and the user's authorization. For direct
   verification, exercise the selected behavior in the chosen checkout using
   authorized tooling and isolated data. Check prerequisites and readiness,
   and stop the affected check when a prerequisite is missing. For a fix,
   capture the original failure where practical, then rerun affected checks
   after the last edit.
3. For retained evidence, use the [run contract](references/run-v1.md).
   Record the reproducible input fingerprint and scope, actual argv, working
   directory, timing, execution status and exact test or journey IDs with
   expected and observed behavior. Read the runner's per-test records or the
   observable output for the exact journey.
   Explicitly flag missing, stale and partial evidence, including zero matching
   tests. A successful exit establishes only command completion.
4. Keep machine-produced reports separate from agent observations. Store
   evidence only in the chosen local or project location, redact sensitive
   values, and clean up only run-owned resources. Report any cleanup left
   incomplete. Return the outcomes and evidence gaps, with links to retained
   artifacts when available. A routine focused check can be reported inline.
   Use the JSON contract when a structured handoff or retained record is needed.

Verify stays in the calling phase. Preserve independent review. Do not start
orchestrate, dispatch agents, implement a fix, commit or publish from verify.
