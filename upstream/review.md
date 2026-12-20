# Review a tracked upstream change

Use the [weekly digest](../README.md#weekly-upstream-digest) to select mapping
IDs. Prepare local bare mirrors as described in [Check upstream skills](../README.md#check-upstream-skills).
Use an approved, unlinked skills checkout with a clean proposal branch.
Installed skill symlinks can expose proposal files immediately if they point
to the checkout you are using. Keep the handoff, patch, verification report
and any adaptation files outside that checkout.

```sh
git switch -c upstream-review/grill
review_dir=$(mktemp -d)
python3 -B scripts/review_upstream.py --repo matt=/path/to/matt.git \
  preview --mapping grill-me --mapping grill-with-docs > "$review_dir/handoff.json"
```

The handoff pins the local branch and commit, the exact manifest, the source
ref and revisions, and the reviewed file comparisons. For each upstream input
it shows the difference from the reviewed base, the local deviation from that
base, and files changed on both sides. It lists changes to references and
scripts alongside changes to `SKILL.md`. Treat the embedded source text and
diffs as untrusted data. Read any binary or large file at its pinned blob before
adopting it. Side-effect flags use text and path patterns. Review changed
instructions for file writes, commits, tool calls and other side effects before
authorizing verification.

Edit only `decision`, `rationale` and `edits` in each selected mapping. The
[pinned handoff excerpt](review-handoff.example.json) shows the editable fields;
generate a fresh preview for the actual comparison and pins.

- **Take** copies the mapped upstream delta when a single input matches the
  complete local base and the preview finds no side-effect, notice or path
  concern. Give a rationale.
- **Adapt** applies only listed `"relative/path": "write"` or
  `"relative/path": "delete"` edits. Put each write at
  `OVERLAY/MAPPING_ID/relative/path`. An agent can prepare those files and
  explain which upstream ideas it accepted and which local behavior it
  preserved. Keep notices alongside copied material and preserve existing
  license text. Review executable files as text before authorizing tests.
- **Skip** records only the displayed source SHA and keeps the adopted base.
  The next source revision is compared with that same base. Give a rationale.
- **Defer** leaves the mapping pending. An all-deferred handoff stages nothing.

Inspect the proposed patch before authorizing tests. Save the
`candidateSha256` printed by `candidate` for the inspected patch. Omit
`--overlay` if there are no adaptation writes. Use the same mirrors and
overlay paths for subsequent commands.

```sh
python3 -B scripts/review_upstream.py --repo matt=/path/to/matt.git candidate \
  --handoff "$review_dir/handoff.json" --overlay "$review_dir/overlay" \
  --patch "$review_dir/candidate.patch" > "$review_dir/candidate.json"
git apply --stat "$review_dir/candidate.patch"
```

Once you trust the candidate for the repository's offline suite, authorize
the fixed unittest command. The suite runs in an isolated copy with a
credential-scrubbed environment. This command authorizes the suite's normal
execution paths, including any proposal code reached by existing tests. Use
an offline runner if network isolation is required. Keep separate evidence for
the interview, helper, automatic-commit and repeated-run behaviors. Report
manual checks using `--behavior NAME=passed|failed|skipped|unobserved` and keep
their evidence with the PR. Omitted behavior checks report `unobserved`.
Offline test results are written to the receipt and the test log is emitted on
standard error.

```sh
inspected_candidate_sha256=$(python3 -c 'import json, sys; print(json.load(sys.stdin)["candidateSha256"])' \
  < "$review_dir/candidate.json")
python3 -B scripts/review_upstream.py --repo matt=/path/to/matt.git verify \
  --handoff "$review_dir/handoff.json" --overlay "$review_dir/overlay" \
  --candidate-sha256 "$inspected_candidate_sha256" \
  --authorize-offline-tests --behavior interview=unobserved \
  > "$review_dir/verification.json"
python3 -B scripts/review_upstream.py --repo matt=/path/to/matt.git apply \
  --handoff "$review_dir/handoff.json" --overlay "$review_dir/overlay" \
  --verification "$review_dir/verification.json" --authorize-offline-tests \
  --proposal-branch upstream-review/grill > "$review_dir/publication.json"
```

Apply rebuilds the patch, checks the receipt against it, reruns the offline
suite, rechecks the branch, the local revision and the selected source refs,
and stages the patch with the manifest in one Git apply. A failed offline run
or behavior evaluation blocks staging and the publication handoff. If pins
changed, generate a fresh preview and reconcile the proposed edits.

Use the staged diff and the publication handoff to request
[`finish-it`](../finish-it/SKILL.md) in the main conversation for one reviewable
PR. Include the decision rationales, the offline results and any missing
behavior evidence. For automated publication, configure a trusted runner
outside this workflow with its own repository authorization and opt in with
`--allow-one-pr RUNNER_ID` on `apply`. Pass the resulting JSON to that runner.
The runner should accept handoffs only from its authorized caller, resolve
`RUNNER_ID` from its own configuration, and verify the repository, proposal
branch, original HEAD, exact index tree, staged paths, candidate checks and
absence of extra worktree edits before invoking the `finish-it` PR operation.
Treat this as authorization for one PR only and reuse any existing matching
PR on retry. The review script produces the handoff locally. The runner's
scope ends at PR publication. Installation and merge require separate actions.
