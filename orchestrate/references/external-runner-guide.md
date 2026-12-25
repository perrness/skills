# External runner guide

Use this guide to launch workflow phases from a program and validate what they
return. The contract is opt-in and independent of any language, model provider
or transport. Interactive sessions are unaffected.

This repository owns the contract. Retrieve these files from a merged commit,
pin that commit and fail explicitly on any other contract version.

| Path in this repository | Purpose |
|---|---|
| `orchestrate/schemas/external-assignment-v1.schema.json` | Assignment, written by the runner |
| `orchestrate/schemas/external-result-v1.schema.json` | Result, written by the phase |
| `orchestrate/schemas/external-observation-v1.schema.json` | Facts the runner records after the phase exits |
| `orchestrate/references/external-phase-v1.md` | [Behavior and field semantics](external-phase-v1.md) for the phase |
| `orchestrate/scripts/validate_external.py` | Reference validator, Python 3.11 or newer without dependencies |
| `orchestrate/fixtures/external-v1/manifest.json` | [Golden cases](../fixtures/external-v1/manifest.json) and schema digests |
| `verify/references/run-v1.md` | Verification Run v1, reused unchanged for evidence |

## Launch a phase

1. Confirm that the session can load the phase's skill and that its installed
   `orchestrate` contains `references/external-phase-v1.md`. Without that file
   a session could start the interactive workflow.
2. Fingerprint the checkout using `git-inputs-v1` from Verification Run v1.
   Include in `snapshotScope` every input that can affect the selected checks,
   all `allowedPaths` and every path changed since `baseRevision`. The validator
   cannot detect an omission, and a narrow scope can hide an edit. The list
   travels in the prompt, so name these files rather than the whole repository.
3. Write the assignment and run the preflight. Launch only on exit code 0.

   ```sh
   python3 -B orchestrate/scripts/validate_external.py check --assignment assignment.json
   ```

4. Start a fresh session with the assigned role. Put the assignment object
   directly in the launching prompt. A path to it conveys nothing.
5. Save stdout, stderr, the transcript and the exit status separately. Extract
   the final message and save its exact bytes as the result. Never repair or
   invent one.
6. Copy the evidence directory, record the observation from the final checkout
   and validate. Compare each path's index and working-tree entries
   from before and after the attempt to find every
   [changed path](external-phase-v1.md#changed-paths). A list of dirty files misses an edit to a file that was
   already dirty.

   ```sh
   python3 -B orchestrate/scripts/validate_external.py check --assignment assignment.json \
     --result result.json --observation observation.json --evidence evidence/
   ```

Exit code 0 from the phase shows only that its process ended. A crash, a
timeout, empty output or invalid JSON is a failed attempt in your own record.

### Assignment fields

Every field is required. Only `input.baseRevision`, `input.revision`,
`input.changeId`, `evidenceDirectory`, `acceptance[].expected`,
`priorFindings[].disposition` and an anchor's `line` may be null.

| Field | Value |
|---|---|
| `version`, `kind` | `1` and `external_phase_assignment` |
| `identity` | Opaque `taskId`, `workflowRunId`, `stageId` and `attemptId`. A retry gets a new `attemptId` and evidence directory. `workflowRunId` is unrelated to a verification `runId`. |
| `phase`, `role`, `mode` | See [roles](#roles-and-permissions) and [modes](#modes-and-approval) |
| `workspace` | Absolute path to the checkout |
| `input` | `checkout` (a safe alias), `baseRevision`, `revision`, `changeId`, `changeState` and `snapshotScope`. Apart from `baseRevision`, the starting point of the change, they mean what they mean in Verification Run v1. Implementation and repair need a `revision`, so the checkout needs at least one commit. A review may have a null `revision`, but its evidence then never counts. Repair and review need a `changeId` and a known `changeState`. For implementation, repair and review, `snapshotScope.paths` cannot be empty. |
| `brief` | Markdown requirements, constraints and answers to earlier decisions by ID |
| `acceptance` | Items with a stable `id`, `criterion`, `expected` and `resultIds`. Implementation, repair and review need at least one item. `resultIds` may be empty without a plan, but a human must then [confirm the evidence](#evidence). |
| `allowedPaths` | Exact files a writer may change. Empty for read-only phases. |
| `evidenceDirectory` | Absolute path where run records are written or read, or null. A writer cannot complete without evidence. |
| `evidence` | Links from the change under review, for a review only |
| `priorFindings` | The full ledger for repair and re-review, each `finding` with its `disposition` from the repair under review, or null. Reset dispositions to null when a new implementation follows, for example after a new plan. |
| `approvals` | `phase`, the `resultSha256` of the exact retained result bytes, and a `reference` to your audit record |

All paths except the two absolute ones are relative, normalized and use
forward slashes.

### Observation fields

| Field | Value |
|---|---|
| `version`, `kind` | `1` and `external_phase_observation` |
| `changedPaths` | Every [changed path](external-phase-v1.md#changed-paths) of the attempt |
| `snapshots` | Identity recomputed from the final checkout, once for the assigned `snapshotScope` and once for each different scope in a cited run. `revision` and `changeId` may be null when unavailable. |

### Result fields

Every field is required. `definition`, `change`, `review`, `input.baseRevision`,
`input.revision`, `input.changeId`, `acceptance[].expected`,
`commands[].exitCode`, `verdict`, `verificationGaps[].acceptanceId` and an
anchor's `line` may be null. The [phase contract](external-phase-v1.md#return-the-result) defines
statuses and payloads.

## Validate the result

The validator prints `valid`, `reasons`, `warnings` and `acceptance`. Exit code
0 means valid, 1 means invalid and 2 means unusable runner input, such as a
bad observation, or an internal fault. An observation is also unusable after
implementation or repair if `changedPaths` and the final fingerprint disagree on
whether the assigned scope changed. Each reason has a `code`, a location
in `at` and a `message`. Only the code is stable. One fault can repeat a code
at several locations.

The layers below run in this order and validation stops after the first one
that fails. Assignment problems win over everything a phase returns.

| Layer | Code | Meaning |
|---|---|---|
| Assignment | `invalid_assignment` | Unreadable, against the schema, or an inconsistent combination of fields |
| | `missing_approval` | The mode requires an approval that is absent |
| Input | `missing_result` | No file or an empty file |
| | `malformed_json` | Not strict JSON. Duplicate keys, nonfinite numbers, unpaired surrogates and text around the object are rejected. |
| | `unsupported_version` | An integer version other than 1 |
| | `schema_violation` | A missing, unknown or mistyped field |
| Identity | `identity_mismatch` | Another task, run, stage, attempt or phase, such as a late reply |
| | `input_mismatch` | The echoed input differs from the assignment |
| | `input_changed` | The checkout or HEAD moved, or a read-only phase ended with different inputs |
| Payload | `status_inconsistent` | The status conflicts with the payload, blockers, decisions or dispositions |
| | `duplicate_id` | An ID is repeated within one list |
| | `acceptance_mismatch` | An assigned item was dropped or reworded, or an unassigned ID was cited |
| | `unsafe_path` | A path is absolute, not normalized or leaves its root |
| | `changed_paths_mismatch` | Reported and observed changes differ |
| | `path_out_of_scope` | A changed file is outside `allowedPaths` |
| Evidence | `evidence_missing` | The citation, run record, result, invocation or artifact is absent or unusable |
| | `evidence_zero_match` | A cited invocation matched no tests |
| | `evidence_not_passed` | The outcome is neither passed nor manual, nothing was observed, or a passed result has no exit status |
| | `evidence_stale` | The run did not cover or match the final inputs |
| Review | `finding_unaccounted` | A disposition or prior finding is missing or unknown, or a new finding is not open |
| | `dispute_without_evidence` | A dispute cites no source |
| | `verdict_inconsistent` | The verdict conflicts with the status or open findings |
| | `reviewer_role_insufficient` | A routine reviewer completed a review that needs `high-risk-reviewer` |

### Evidence

Each citation is checked in this order and reports its first failing rule.

1. The path stays inside the evidence directory after resolving symlinks, the
   run is `version: 1` and exactly one result has the cited ID.
2. Every cited invocation exists and none matched zero tests. A `passed`
   result needs at least one invocation, each with an exit status. A nonzero
   suite exit does not disqualify an exact test that passed.
3. The outcome is `passed` or `manual`, something was observed, and all
   artifacts exist inside the run directory. A `passed` result needs a nonempty
   `runnerReport` or `toolOutput`. A `manual` result needs a nonempty artifact
   of any provenance, so that a human has something to confirm.
4. The run scope covers the assigned scope and every changed path.
5. The start, end and final snapshots match and none is unknown.

An item is met only through its assigned `resultIds`, and each of them must be
cited. Extra citations are allowed, but every citation for the item must
qualify. `acceptance` then reports `met`,
`pending_confirmation` or `unmet` per ID. Use it only from a valid report.
Items are `unmet` when validation stopped before evidence.

- An item without assigned `resultIds` needs at least one citation and never
  reports more than `pending_confirmation`. The human confirms that the cited
  result proves the criterion. Carry `resultIds` forward unchanged between
  assignments. Only a plan or a human may set them, never an implementer's
  citations.
- `manual` evidence always reports `pending_confirmation`. Ask a human and keep
  the confirmation in your own record by acceptance ID, run and result ID.
- Evidence problems invalidate only a completed implementation or repair.
  For reviews and unfinished work they appear as `warnings`.

### Artifact ownership

| Artifact | Author |
|---|---|
| Assignment, observation, raw output, transcript, exit status, confirmations | Runner |
| Result | Phase. The runner stores the exact bytes. |
| Run records and their reports | Implementer through `verify`, or a verification step of the runner. The runner copies them on receipt and keeps raw reports separate. |

## Act on the outcome

| Outcome | Next step |
|---|---|
| Invalid result | Mark the attempt failed, keep the raw output and start no dependent phase. Recompute the input before a retry, since edits may remain. |
| `blocked` or `failed` | Keep partial edits visible. Resolve the blocker, then start a new attempt. |
| `needs_decision` | Ask a human. Put the answer in the next `brief` under the decision ID. |
| `evidence_stale` | Rerun the checks on the final checkout. |
| `input_changed` in a review | Review again. |

A plan may revise an assigned `expected` or `resultIds`, and the validator does
not flag it. Before you hand a plan on, compare its `expected` and `resultIds`
with what you assigned.

If the implementer cannot run the checks, produce the run record yourself
against its final checkout. Then start a new attempt with that input and
an `evidenceDirectory` that holds the record, so the result can cite it.

The workflow succeeds only when all of these hold for the final input:

- A valid, completed review by a fresh session with a sufficient role.
- A verdict other than `request_changes`.
- Every acceptance ID `met`, or `pending_confirmation` with a recorded human
  confirmation.
- No `verificationGaps` entry that names an acceptance ID.
- Every approval and stop the mode requires.

Show remaining medium and low findings, questions and general gaps to a human.

Only a valid, completed review closes findings. After a blocked or failed
review, keep the earlier status of prior findings and add its new ones. An
implementer's `fixed_claimed` or `disputed` never closes one.

## Modes and approval

An approval is your statement that a human approved those exact result bytes. A
file or a phase's own words cannot supply it. Get a new approval when scope or
acceptance changes.

| Mode | Approval required in the assignment |
|---|---|
| `supervised` | The previous phase's result for every phase after investigation, including review, repair and re-review. The [phase contract](external-phase-v1.md#check-approval) lists each one. After a new implementation, the review needs `implementation`, so [reset old dispositions](#assignment-fields). |
| `balanced` | The plan, for implementation and repair. Stop for human review after the final review. |
| `autonomous` | None. Use it too for a single read-only phase outside a workflow. |

No mode authorizes a commit, push, merge or publication.

`correct` is not a phase, and a runner must not start it on its own. Turn a
proposal that a human selected and approved into a normal implementation
assignment. Repair review findings with phase `repair`, which uses `implement`.

## Roles and permissions

Use the existing role definitions. The contract adds no provider-specific
copies.

| Role | Phase | Permissions to enforce |
|---|---|---|
| `investigator`, `designer`, `planner` | `investigation`, `design`, `plan` | Read the checkout, run inspection commands and write disposable temporary files |
| `implementer` | `implementation`, `repair` | The same, plus write `allowedPaths` and the evidence directory |
| `reviewer`, `high-risk-reviewer` | `review` | Read-only as above, plus read the evidence. Always a fresh session. |

Deny delegation, Git ref changes, remote writes and publishing to all of them.
Role text alone does not enforce this. Commits on other refs and pushes are
invisible to the validator.

Choose the reviewer from the complete diff using `pr-review` step 2, and
choose `high-risk-reviewer` when unsure. If a routine reviewer returns
`blocked` with `requiredRole: "high-risk-reviewer"`, start a fresh high-risk
review. Assess the full revised diff again after each repair.

Take model and effort from the role definition or local settings. If a
required model is unavailable, record the stage as blocked with the role,
model if known, cause and pending stages. Start no dependents and never
substitute a role or model.

## Check a consumer against the fixtures

```sh
python3 -B orchestrate/scripts/validate_external.py fixtures
```

This checks the schema digests and every case. To test your own
implementation, read each case in the manifest. Paths are relative to it.

| Field | Meaning |
|---|---|
| `assignment`, `result`, `observation`, `evidence` | Inputs. A null `result` is a preflight. |
| `schemaValid` | What any Draft 2020-12 validator says about the result, or null if there is no JSON to check |
| `valid`, `reason` | The expected answer and its only reason code |
| `acceptance` | The expected state of each acceptance ID |

The manifest has no cases for an unusable observation, because those exit with
code 2 and give no reason. Test these rules separately. With a result, the
observation must:

- exist, be strict JSON and follow its schema
- use normalized relative paths
- list each snapshot scope once, ignoring path order
- include a snapshot of the assigned `snapshotScope`
- for implementation and repair, list a changed path inside the assigned scope
  exactly when that scope's fingerprint changed (skipped if the assigned or
  final `changeId` is null)

Fingerprints in the fixtures are synthetic. Schemas use a small keyword set and
no `pattern` or conditionals, so path and cross-field rules exist only in the
validator and this guide. `1.0` is a valid integer in JSON Schema and `true`
is not.

## Compatibility

Version 1 schema files do not change after merge, and the manifest records
their SHA-256 digests. Clarifications and extra fixtures may be added. Any
change to accepted documents or their meaning gets new `-v2` files beside
version 1. Unknown fields are rejected, so an added field also needs version 2.

## Limits

- The validator trusts the observation. It does not recompute fingerprints or
  check that approval digests match a retained result.
- It cannot judge whether a report supports its result ID or notice a finding
  ID reused for a different problem.
- New Git-ignored files are invisible unless they are in the assigned
  `snapshotScope` or `allowedPaths`, or the writer names them in `deviations`.
- It checks one phase at a time. Workflow success is the runner's rule.
- Evidence freshness supports only Git checkouts through `git-inputs-v1`.

## Open questions for adapters

- Whether each client's structured-output option accepts these schemas,
  including `$schema`, `$id` and enums with integers or null. An adapter may
  need to strip annotations. `codex exec --output-schema` and Claude Code's
  `--json-schema` exist but have not been tried with them.
- How to extract the final message from each client, including any code fence.
  The validator accepts only the bare object.
- How each client enforces the permissions above.
- How to start a top-level session in a given role in each client. Role files
  are written for agents that a main session dispatches.
- How to handle very large scopes, whose path list may not fit in a prompt.
