---
name: pr-review
description: >
  Thorough, senior-level code review of a GitHub pull request, a git branch, or
  both (e.g. a PR plus local unpushed work), combining its own review with a
  parallel code-review sub-agent for a second opinion. Reviews for
  correctness, production failure scenarios, architecture and repo
  conventions, security, concurrency, data consistency, backwards
  compatibility, meaningful missing tests, SOLID/DRY, clean code, readability
  and modern idioms, then reports merged findings ranked from most to least
  important. Use this skill whenever the user asks to review, check, look
  over, sanity-check or "give feedback on" a PR, pull request, branch, diff,
  changeset or their local changes; pastes a GitHub PR URL or number; asks
  "is this ready to merge?" or "anything wrong with my changes?"; or wants a
  second opinion before approving or opening a PR — even if they don't say
  "code review" explicitly. Prefer this over invoking the code-review agent
  directly.
---

# PR / Branch Review

Act as a pragmatic staff engineer reviewing a colleague's change. The goal is to
catch what would hurt in production or slow the team down later — not to
produce the longest list. One real data-loss bug matters more than twenty nits,
so the report is ordered by importance and every finding has to earn its place.

This skill is **read-only**: don't edit files, commit, push, approve, or post
comments on GitHub. Report in chat; the user decides what to do with it.

## 1. Work out what to review

Interpret the request into one of these targets:

| User says | Target | Diff |
|---|---|---|
| PR number / URL | that PR | PR base → PR head |
| branch name | that branch | merge-base(default branch, branch) → branch |
| "my branch", "my changes", nothing specific | current branch | merge-base(default branch, HEAD) → working tree (include staged + unstaged) |
| "both" / PR + local | PR **and** the local branch it's built from | PR diff, plus local commits not yet pushed and uncommitted changes, called out separately |

If the current branch has an open PR (`gh pr view --json number` succeeds), treat
"review my branch" as reviewing that PR and also include any local, unpushed
work — that's the usual meaning of "both". Only ask the user if the target is
genuinely ambiguous (e.g. several candidate PRs).

Useful commands (adapt as needed):

```bash
# default branch
gh repo view --json defaultBranchRef -q .defaultBranchRef.name \
  || git symbolic-ref --short refs/remotes/origin/HEAD | sed 's@^origin/@@'

# PR metadata, discussion, CI
gh pr view <N> --json number,title,body,author,baseRefName,headRefName,headRefOid,files,commits,additions,deletions,url
gh pr view <N> --comments
gh api repos/{owner}/{repo}/pulls/<N>/comments --paginate   # inline review comments
gh pr checks <N>

# branch diff (three dots = changes since merge-base)
git fetch origin --quiet
git diff --stat origin/<base>...<branch>
git diff origin/<base>...<branch>
git log --oneline origin/<base>..<branch>

# local work not in the PR yet
git log --oneline @{upstream}..HEAD
git diff HEAD            # uncommitted
```

To read full files at the PR head without disturbing the user's working tree,
use `git show <sha>:<path>` or a temporary worktree
(`git fetch origin pull/<N>/head && git worktree add --detach /tmp/review-<N> FETCH_HEAD`),
and remove it when done (`git worktree remove /tmp/review-<N>`). Never
`git checkout` / `git switch` the user's working copy.

## 2. Launch the second-opinion reviewer

As soon as the target is resolved, start the built-in **`code-review`** agent in
**background** mode so it works in parallel while you do your own review. Two
independent passes catch more, and a finding both reviewers reach on their own
is much more likely to be real.

Give it everything it needs, since it has none of your context:

- Repo path to review in — the user's repo if the target is the current
  branch/working tree, otherwise the temporary worktree from step 1.
- Exact diff range (`origin/<base>...<head-sha>`) and, for "both", which
  local commits / uncommitted changes are in scope.
- PR title/body or a one-paragraph summary of the change's intent.
- The focus areas: correctness, production failure scenarios, security,
  data consistency, concurrency, backwards compatibility, architecture,
  meaningful missing tests.
- Ask it to return each finding with `file:line`, a concrete failure
  scenario, a severity (Blocker / High / Medium / Low) and its confidence.

Don't wait on it or poll — continue with steps 3–4. If the agent isn't
available or fails, carry on alone and note "second-opinion reviewer
unavailable" in the report's scope line.

## 3. Build context before judging

A diff alone hides most real bugs — they live in the interaction between the
changed lines and the code around them. Before writing findings:

1. **Intent.** Read the PR title/body, linked issue(s) and commit messages. Know
   what the change is *supposed* to do so you can spot where it doesn't.
2. **Repo conventions.** Skim whatever exists of: `AGENTS.md`,
   `.github/copilot-instructions.md`, `CONTRIBUTING.md`, `README`, ADRs /
   `docs/architecture*`, and lint/format configs. Look at 1–2 neighbouring
   modules that do something similar. "Best practice" means *this repo's*
   established patterns first, general industry practice second.
3. **Full files, not hunks.** Open every changed file in full (or the relevant
   class/function). For changed signatures, public APIs, DB schemas, events,
   config keys or shared utilities, search for callers/consumers — breakages
   usually show up there.
4. **Existing discussion & CI.** Note unresolved review threads and failing
   checks so you don't duplicate them and can say whether earlier concerns
   were addressed.

For large changes (roughly >1500 changed lines or >40 files), triage: review
the high-risk files deeply first (auth, money/data writes, migrations,
concurrency, public contracts, infra/config), skim generated code, lockfiles,
snapshots and pure renames. Say in the report what got only a light pass.

## 4. Review

Go through the change with these lenses, roughly in priority order. The
detailed checklist for each lens is in
[references/review-checklist.md](references/review-checklist.md) — read it
before reviewing.

1. **Correctness** — does it do what it claims, for all inputs, including edge cases?
2. **Production failure scenarios** — timeouts, partial failure, retries, bad input, load, missing config, deploy/rollback.
3. **Security** — authz/authn, injection, secrets, PII, trust boundaries.
4. **Data consistency** — transactions, idempotency, migrations, invariants, dual writes.
5. **Concurrency** — races, shared mutable state, ordering, locking, async misuse.
6. **Backwards compatibility** — API/event/schema/config contracts, rolling deploys, old clients/data.
7. **Architecture** — fits repo layering and boundaries, right responsibility in the right place, coupling.
8. **Meaningful missing tests** — untested behaviour the change introduces or fixes.
9. **Design & maintainability** — SOLID, DRY (without premature abstraction), clean code, naming, readability, modern idioms for the language/framework version actually used.

### Keep the signal high

- **Verify before reporting.** For each candidate finding, re-read the code
  path and check whether it's already handled elsewhere (caller validation,
  framework behaviour, a guard further up, a DB constraint). If you can't
  confirm it, either drop it or report it as a question.
- **Describe the concrete failure.** "Possible NPE" is weak; "`customer.address`
  is null for B2B customers (see `CustomerMapper:42`), so `/quotes` returns 500
  for every B2B quote" is useful. A finding without a plausible scenario is
  usually a nit.
- **Scope to the change.** Review what the change adds or modifies. Mention a
  pre-existing problem only if the change makes it worse, depends on it, or
  it's serious enough that the author should know (under *Pre-existing*).
- **Don't do the linter's job.** Skip formatting/import-order/style issues the
  repo's tooling enforces. Mention style only when it hurts readability.
- **Respect the repo's choices.** Don't push a different architecture or
  library than the codebase uses unless the current approach causes a real
  problem.
- **One finding per root cause.** If the same issue repeats in 6 places,
  report it once and list the locations.

## 5. Merge with the sub-agent's findings

When the `code-review` agent finishes, read its result once and combine it
with your own list:

1. **De-duplicate** by root cause, not wording. If both of you found it, keep
   the clearer write-up, tag it `[both]`, and raise its confidence — two
   independent reviewers agreeing is strong evidence.
2. **Verify everything that only the sub-agent found** against the actual code
   the same way you verified your own. It works with less context and can be
   wrong. Keep confirmed ones tagged `[sub-agent]`; downgrade unconfirmed ones
   to *Questions*; drop ones you've shown to be false.
3. **Resolve disagreements** (e.g. different severities) by looking at the code
   and deciding — don't average. If it's genuinely a judgment call, mention
   both views in one line.
4. Your own unique findings get `[primary]`.

Then rank the merged list as one — the source tag is informational, never a
sort key.

## 6. Rank the findings

Order by **impact × likelihood**, not by file order, lens or source. Use these
severities:

| Severity | Meaning | Typical examples |
|---|---|---|
| 🔴 **Blocker** | Must fix before merge. Will cause an incident, data loss/corruption, security hole, or breaks consumers. | auth bypass, non-idempotent payment retry, destructive migration, removed field still consumed |
| 🟠 **High** | Should fix before merge. Likely bug or failure under realistic conditions. | unhandled timeout path, race on shared state, wrong transaction boundary, missing test for core new logic |
| 🟡 **Medium** | Fix soon. Real maintainability/robustness cost or a less likely failure. | layering violation, duplicated business rule, leaky abstraction, unclear error handling |
| 🔵 **Low** | Worth improving; won't hurt much if left. | naming, small readability, minor modernisation |
| ⚪ **Nit** | Optional polish. Keep this list short — or omit it. | tiny wording, trivially simpler expression |

Within a severity, put higher-confidence, wider-blast-radius and `[both]`
findings first. Give each finding a confidence (High / Medium / Low).
Low-confidence items belong under *Questions* unless the potential impact is
severe.

## 7. Report

Write the report in chat using this structure. Number findings continuously
across severities so the user can refer to them ("fix 1–3").

```markdown
# Review: <PR #N title | branch name>

**Scope:** <base>...<head> · <files> files · +<add>/−<del> · <what was reviewed lightly or skipped, if anything>
**Reviewers:** primary + code-review sub-agent (<n> shared, <n> sub-agent only, <n> sub-agent findings dropped as false positives)
**Verdict:** <Request changes | Approve with comments | Approve> — <one sentence why>
**CI:** <passing / failing (which) / not available>

## Findings

### 🔴 Blocker
1. **<Short, specific title>** — `path/to/file.ext:120-134` · Confidence: High · [both]
   **Problem:** <what is wrong, concretely>
   **Impact:** <the failure scenario: when it happens, who/what is affected>
   **Fix:** <specific suggestion; include a short code snippet when it makes the fix clearer>

### 🟠 High
2. ...

### 🟡 Medium
...

### 🔵 Low
...

### ⚪ Nits
- `file:line` — <one line each>

## Missing tests
Behaviour-focused gaps only, most important first:
- <scenario that should be tested> — <why it matters / which finding it guards> — <suggested test location>

## Questions for the author
- <things neither reviewer could verify, assumptions, intent questions>

## Pre-existing issues (not introduced by this change)
- <only if worth knowing>
```

Guidelines for the report:

- Omit empty sections and severity headings with no findings — don't write
  "None".
- No praise / "what's good" section; spend the words on findings.
- Use `path:line` references that exist in the **head** version of the file.
- When reviewing "both", tag findings that only exist in local unpushed or
  uncommitted work with `(local, not in PR)`.
- If there's nothing significant, say so plainly with a short verdict instead
  of inventing findings to fill the template.
- Clean up any temporary worktree before finishing.
