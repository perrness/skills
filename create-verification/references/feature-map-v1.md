# Feature map version 1

The generator accepts one UTF-8 JSON object with all fields below. Each object
rejects unknown or duplicate keys. The [notes example](../fixtures/features.json)
is a complete input.

| Field | Type and meaning |
|---|---|
| `version` | Integer `1` |
| `project` | Project slug used to name the skill `verify-<project>` |
| `setup` | Object with the environment and lifecycle fields below |
| `checks` | Nonempty object keyed by check slug. Each value has `argv` and `cwd`. |
| `journeys` | Array of one to five journey objects with unique IDs and at least one failure path |

Slugs contain at most 57 ASCII lowercase letters, digits and single hyphens.
A hyphen separates nonempty groups of letters and digits. All text fields
must contain a non-whitespace character unless otherwise specified. Embedded
NUL characters are disallowed in text fields.

## Setup

`surface` is one of `ui`, `api` or `cli`. The other fields are arrays of
nonblank strings.

| Field | Describe |
|---|---|
| `drivers` | Existing project tools or scripts that exercise the surface |
| `prerequisites` | Required tools, configuration names and resources |
| `build` | How to build the app |
| `data` | How to obtain isolated test data |
| `start` | How to start the app |
| `readiness` | How to determine that the app is ready for the journey |
| `cleanup` | Which run-owned resources to remove and what evidence to retain |

`drivers`, `prerequisites`, `build` and `start` can be empty when absent or
unnecessary. Use configuration names or paths in place of secret values.

## Checks

`argv` is an array of strings beginning with a nonblank executable name or
path. Subsequent arguments may be empty strings. `cwd` is a relative
directory under the checkout, with `.` for the checkout root. Command
arguments are inert while generating the skill. A session exercising the app
reviews and passes individual arguments directly to the executable.

## Journeys

| Field | Type and meaning |
|---|---|
| `id` | Stable, unique journey slug |
| `goal` | User goal |
| `startingConditions` | Nonempty array of initial conditions |
| `interactions` | Nonempty array of steps in order |
| `expectedOutcome` | Result observable at the app surface, including an expected rejection for a failure path |
| `checkNames` | Nonempty array of names drawn from `checks` |
| `artifacts` | Nonempty array of evidence paths relative to the run directory |
| `failurePath` | Boolean marking a journey that exercises an error or rejection |
| `status` | String `unverified` in the generated index |

Use forward slashes in `cwd` and `artifacts` and omit absolute paths and
parent-directory traversal. Artifact paths name entries within the run
directory. A verification session checks the resolved locations, including
symlinks, before running commands or writing evidence. It records observations
with the run evidence.
