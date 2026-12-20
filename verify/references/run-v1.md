# Verification run version 1

[Example run](../fixtures/run.json) uses an illustrative checkout alias, a
reproducible input fingerprint and captured output from a disposable suite.
The JSON is a summary assembled by the observer. A runner report keeps its
original format, with sensitive details redacted where necessary. Record
redactions in `gaps` if they limit inspection.
Use UTF-8 JSON and camelCase field names.

| Field | Meaning |
|---|---|
| `version` | Integer `1`. |
| `runId` | Unique opaque string. Finalize one immutable record per run. A retry gets a new ID and its own files. |
| `checkout` | Safe identifier for the exact checkout. Use a local alias when paths expose private details. |
| `revision` | Full revision tested, or null when unavailable. |
| `snapshotScope` | Input identity scheme and scope shared by the start and end snapshots. See below. |
| `changeId` | Reproducible fingerprint of the scoped inputs, or null if unavailable. Record it even for clean inputs when the scheme supports it. |
| `changeState` | `clean`, `changed` or `unknown` for the scoped inputs. Record unknown and describe the gap when reliable comparison is unavailable. |
| `startedAt`, `endedAt` | UTC timestamps in ISO 8601 with `Z`. |
| `endSnapshot` | Object with `checkout`, `revision`, `changeId` and `changeState` checked after execution and before removing any disposable checkout. The top-level values describe the start. |
| `invocations` | Object keyed by unique invocation ID. |
| `results` | Array with one result per selected exact test or journey ID. |
| `cleanup` | Object with `status` (`complete`, `incomplete` or `notNeeded`) and `details` describing run-owned resources removed or left behind. |
| `gaps` | Array of strings describing missing, stale or partial evidence, or an empty array. |

An invocation records `argv` as the actual argument vector (redact only
sensitive values), `cwd` as a checkout-relative directory such as `.`,
`startedAt` and `endedAt` in UTC, and integer `exitCode` or null when no exit
status is available. Log a failed launch as an attempted invocation. An
unattempted command belongs in the reason for the gap rather than in
`invocations`. Set `matchedCount` to a confirmed test count, including zero,
or null when the tool supplies no count or none applies.

A result has an exact `id` as used by the runner or project's journey map,
`invocationIds` referencing the invocations used as evidence (possibly empty),
`outcome`, `expected`, `observed` (null when unavailable), and `artifacts`
(possibly empty). Each artifact has a `path` relative to the run directory
and `provenance` of `runnerReport`, `toolOutput` or `agentObservation`.
Keep artifact paths within the selected directory after resolving symlinks.
Record a genuinely manual observation as `agentObservation` if saved.
Preserve the evidence sources separately even if the summary points to both.

| Outcome | Required basis |
|---|---|
| `passed` | Fresh evidence for the exact ID shows the expected observation. An expected rejection can pass. |
| `failed` | Fresh evidence for the exact ID shows a mismatch. |
| `skipped` | Explicit runner skip or deliberate omission with its reason. |
| `blocked` | A missing prerequisite or setup failure prevents the observation. |
| `manual` | A human or interactive check was performed. Record what was actually observed and whether it met the expectation. |
| `unknown` | Evidence for the exact ID is missing, stale, or insufficient for a conclusion. A zero-match run belongs here even if the executable exited 0. |

## Input identity and freshness

Before running, identify the files that can affect the selected checks.
Include relevant staged, working-tree and untracked inputs, including local
configuration consumed by the check. Exclude generated evidence and other
outputs unless they are also inputs. Recheck the scope for additional inputs
at the end and during review. If the scope changes during the run, set the
end identity to unknown and record the freshness gap.

For Git, `snapshotScope` is an object with `scheme: "git-inputs-v1"` and
`paths`, the unique list of literal checkout-relative input file paths in
Unicode code point order (UTF-8, forward slashes, without traversal). Derive
`changeId` as the lowercase SHA-256 of a JSON array of rows in that order.
Use the bytes from Python's
`json.dumps(rows, ensure_ascii=True, separators=(",", ":")).encode("ascii")`
or an equivalent serialization with no trailing newline. Each row is
`[path, indexEntries, worktreeEntry]`.

- Read index entries using `git --literal-pathspecs ls-files --stage -z -- <path>`.
  Encode each as `[stage, mode, objectId]`, sorted by numeric stage.
  The stage is an integer and the Git mode and full object ID are strings.
  An untracked or index-deleted path has an empty list.
- Read the working-tree file directly. Encode `[mode, sha256]` with the
  lowercase SHA-256 of its raw bytes. Use Git mode `100644` for a regular
  file, `100755` if its owner executable bit is set, or `120000` for a
  symlink and hash its link target bytes. Use null for a missing path.
  Include any relevant link targets in the scope and mark identity unknown
  if a relevant input cannot be represented or read reliably.

To reproduce the example, copy `evals/fixtures/app.py` and
`evals/fixtures/verify/test_app.py` to a disposable checkout root, place
`app.py` in a SHA-1-format Git index as mode `100644` and keep
`test_app.py` untracked. Both working-tree files use mode `100644`.

For other workspace systems, record the provider in `snapshotScope.scheme`
and its resolvable input scope in `snapshotScope`. Use an identifier a
reviewer can resolve or recompute against that scope. When no such identity
is available, set `changeId` to null and `changeState` to `unknown` and
describe the gap.

Compare the start, end and intended final checkout, revision, scope and
fingerprint. Confirm execution followed the last relevant edit and inspect
the referenced reports for the exact ID and observation. A shared revision,
timestamp, exit code or suite summary alone cannot establish a fresh pass.
Flag changed or unverifiable inputs and mark uncovered IDs individually.
Keep earlier runs as historical evidence and record retries separately.
