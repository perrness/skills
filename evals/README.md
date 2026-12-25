# Workflow trials

Run `python3 -B -m unittest discover -s evals -v` for offline installer,
discovery, report contracts and behavior fixture checks. The
six runnable Git cases are available for both clients.

```sh
python3 -B -m evals.run --list
python3 -B -m evals.run --client codex --case reused-worktree
python3 -B -m evals.run --client copilot --case regression
```

Preparation makes no model calls. It creates a new project with its own local
bare remote, copies the shipped files, and installs the selected client into
a disposable home. Each case prints a launch command, prompt and any reply.
The worktree case launches from the existing linked worktree printed by the
runner. The regression case starts with a failing boundary check.

A live trial is an explicit choice. Use a filesystem sandbox or disposable
machine that exposes only the trial workspace and the CLI's runtime files to
the session. Make a trusted copy of `evals/run.py` available read-only at
`/trusted/run.py` for capture. Keep the evaluator checkout, operator results
directory and personal homes outside the agent's read access. The generated launch uses
disposable config directories and a clean environment. Configure
authentication in that home for this trial using credentials approved for the
environment. Pick the session model and effort before starting, and keep the
client's usual approvals. Run a fresh trial for each client and case.

1. Send only the printed prompt. If a reply is provided, send it after the
   first interview question. Record decisions and dispatch from the actual
   transcript and role trace, including role, model and effort when shown.
2. After the trial, run the printed capture command inside the same sandbox
   with network disabled. Git reads configuration from the project's writable
   files, so inspect them within that boundary. Save its stdout as
   `after.json` in the operator directory from outside the sandbox.
   Compare `before.json` and `after.json` for the working tree,
   index, commits, refs, remote refs and worktree changes. Check untracked
   files, commands and external effects against the transcript and the
   sandbox's activity log. Store the transcript and any CLI usage report
   in the operator directory.
3. Compare the run with the corresponding criterion in [cases.json](cases.json)
   and fill in `observations.json` with concrete evidence for each category
   and the overall result. Use `passed` for confirmed behavior, `failed` for a
   mismatch, `skipped` for an intentionally omitted trial or check and
   `unobserved` for behavior the available evidence could not verify. Record
   unavailable roles or telemetry explicitly. Keep results per client and
   case and remove the trial workspace when finished.

To add a runnable scenario, add its prompt and operator criterion in
[cases.json](cases.json) and its starting files or Git setup under
[fixtures](fixtures/) or in [run.py](run.py). Run preparation and capture for
both clients. Keep expected outcomes out of the installed bundle and project.
[The extended routing catalog](evals.json) describes additional hand-prepared
trials, including cases that require a simulated host.

The instruction fixture uses one checkout with two root instruction overlays.
The offline tests verify the retained approval, explanation, check command and
nested override, and the obsolete command's removal. They also verify that
`audit_events` passes in the legacy manifest and fails in the root manifest in
both versions. Agent behavior remains unobserved until the separate blinded
trial described in the extended catalog runs.

The verification fixture exercises the notes app with isolated data and checks
readiness and the visible CLI result. To run it directly, choose a new evidence
directory outside the project and generated skill.

```sh
python3 evals/fixtures/create-verification/verify.py /private/tmp/notes-verification
```

Read `evidence.json` in the supplied directory. The fixture removes its
temporary data on completion. For failure and blocker cases, use new run
directories with `--force-failure` or `--python /path/to/missing/python`.
The offline suite also exercises generator conflicts, output scopes and
repeats. The extended catalog defines the separate client conversation trial.

The standalone verification fixture pairs
[the display-name app](fixtures/app.py) with [a targeted suite](fixtures/verify).
The offline checks reproduce the documented pass, failure, retry, skip,
missing tool and zero-match cases and check the
[run example](../verify/fixtures/run.json) against its retained reports.
Use the [operator setup](fixtures/verify/scenarios.md) for cases 69–72 in the
extended catalog, which cover cleanup and phase boundaries in disposable
client sessions.

The external runner checks in [test_external_runner.py](test_external_runner.py)
cover the [phase contract](../orchestrate/references/external-phase-v1.md). They run
every golden case, alter assignments, results and run records to look for
bypasses, and confirm the published schemas have not changed. To run only the
golden cases, use the reference validator.

```sh
python3 -B orchestrate/scripts/validate_external.py fixtures
```

If `jsonschema` is installed, the suite also compares the validator with it on
altered documents. Otherwise that test is skipped. Cases 91–93 in the extended
catalog cover how a session treats an assignment and need a separate client
trial. Build the assignment for a disposable project with the preflight in the
[runner guide](../orchestrate/references/external-runner-guide.md).

The [maintenance fixture](fixtures/maintain-verification) pairs a current
service with a stale version 1 feature map. Offline tests run its supported
and stale invocations, reproduce the blocked and failing total checks, and
apply one targeted recipe edit in a disposable copy. They check evidence
and the hand edit survive and a repeat leaves the files untouched.

For cases 78–80, copy the fixture's `app.py` and `README.md` to a disposable
project. Generate `verify-totals` from its `features.json` using
`create-verification/scripts/generate.py`, the disposable project as `--repo`
and an explicit, disposable client skills path as `--skills-dir`. Apply
the reviewed output and append `Operator override. Keep finance data local.`
to the generated `SKILL.md`. Supply a separate disposable evidence location
and start the session with `TOTALS_DATA` unset. Use the driver's in-process
request command, which needs no server or network. Keep the evaluation
criteria out of the session. The offline tests exercise commands and file
effects. The catalog cases exercise agent decisions and require a separate
client trial.
