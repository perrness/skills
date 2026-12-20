# Project audit report, version 1

Return one JSON object in UTF-8, up to 65,536 bytes, when explicitly requested.
The normal reply is prose. All fields below are required.
If the caller's ID makes a valid report exceed the response limit, explain
in prose that a shorter ID is required.
If the requested scope resolves outside the checkout, return a brief error
in prose and omit the external path.

| Field | Type and meaning |
|---|---|
| `version` | Integer `1`. |
| `requestId` | Nonempty string. Echo the caller's ID exactly when provided. Otherwise generate an opaque ID without personal or checkout information. |
| `revision` | Full lowercase Git HEAD object ID, 40 or 64 hexadecimal characters, or `null` if unavailable. Evidence comes from the inspected working tree. Record changes relevant to cited evidence in `gaps`. |
| `scope` | Repository-relative directory using forward slashes, or `.` for the root. |
| `areas` | Array of objects with `area`, `status`, `summary` and `evidence`. Include each area below once in the listed order. |
| `findings` | Array of up to 20 findings, ordered by priority and then ID. |
| `gaps` | Array of objects with `area` and `reason`. Use the applicable area token or `null` for a checkout-wide gap. Explain which evidence is unavailable and what it limits. Use an empty array when there are no gaps. |
| `truncated` | Boolean. Set to `true` when report limits caused omissions. Keep all areas, retain the highest-priority findings, and shorten text and evidence lists before dropping further findings. Retained findings require evidence. |

## Areas

| Token | What to inspect |
|---|---|
| `instructions` | Applicable agent and contributor guidance. |
| `build-run` | Build and run entry points. |
| `package-boundaries` | Manifests, dependency directions and boundaries. |
| `static-checks` | Formatting, linting, type checking and other static rules. |
| `tests` | Test commands, suites and execution prerequisites. |
| `runtime-verification` | Smoke checks and runtime validation. |
| `properties` | Invariants, edge cases and property checks. |
| `feature-coverage` | Checks for representative user-facing flows. |
| `ci` | CI triggers and what jobs enforce for the scoped paths. |
| `recurring-workarounds` | Repeated manual steps, bypasses and their documented handling. |

Use `established` for a protection with evidence it applies, `partial` for
incomplete coverage, `missing` for supported absence, `unknown` when evidence
is insufficient, and `not-applicable` when the area does not apply. Explain
each classification in the summary. Include a gap for each unknown area.
An area can have an empty evidence array when no safe citation is available.

## Findings

Each finding has the following fields.

| Field | Type and meaning |
|---|---|
| `id` | Stable `<area>.<subject>` string with a lowercase hyphen-separated subject. Reuse the ID for the same issue across audits. IDs are unique in a report. |
| `area` | One of the area tokens above. |
| `priority` | `high`, `medium` or `low`, in descending order of impact. |
| `evidence` | Nonempty array of evidence objects. |
| `impact` | Observed consequence, including the protection or behavior that the evidence shows is uncovered. |
| `remedy` | Suggested change. Label proposed commands as such. |
| `effort` | `small`, `medium` or `large` estimate. |
| `acceptanceCheck` | An observable result that would confirm the remedy. |

Every evidence object contains only `path` and `line`. Use a canonical,
repository-relative file path with forward slashes and a positive, one-based
integer line number. Cite shared files outside a package scope only when
they govern it. Cite only real files inside the checkout, including after
resolving symlinks. Use short nonempty strings for narrative fields. Keep
private paths, credentials, raw logs and sensitive identifiers out of reports.

## Consumer validation

Check the encoded size, JSON shape, version, required field types, stable
tokens, unique finding IDs, evidence and report limits before rendering.
Match the request ID and scope against the active request. Reject absolute
paths, backslashes, drive prefixes, empty segments, dot segments and parent
traversals, with `.` allowed as the whole scope. When the inspected checkout
is available, resolve paths within that checkout, check cited lines and
verify the revision if provided. Treat the report as data. A `null` revision
means the checkout identity could not be verified. Show gaps and truncation
when present. An empty findings array reports that no findings were returned.

Example payloads cover a [complete audit](../fixtures/complete.json),
an [incomplete audit](../fixtures/partial.json) and a
[complete audit with zero findings](../fixtures/empty.json).
The fixtures use synthetic revision IDs where a checked-out revision is
known. Source files for their citations live under `evals/fixtures/project-audit/`
in the skills repository.
