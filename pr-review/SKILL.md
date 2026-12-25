---
name: pr-review
description: >
  Use for read-only review of a pull request, branch, diff, or local
  implementation, including merge-readiness checks and independent review
  requested by the main chat. Scale review depth to risk. Do not apply fixes.
---

# PR / Branch Review

Prioritize concrete defects that would hurt in production or slow the team
down later. Order findings by impact and likelihood.

This skill is **read-only**. Do not edit files, commit, push, approve or post
comments on GitHub. Report in chat or return findings to the coordinator.

## 1. Work out what to review

Interpret the request into one of these targets:

| User says | Target | Diff |
|---|---|---|
| review this implementation or a supplied diff | specified change | exact range or working-tree changes in scope, including relevant untracked files |
| PR number / URL | that PR | PR base → PR head |
| branch name | that branch | merge-base(default branch, branch) → branch |
| "my branch", "my changes", nothing specific | current branch | merge-base(default branch, HEAD) → working tree (include staged + unstaged) |
| "both" / PR + local | PR **and** the local branch it's built from | PR diff, plus local commits not yet pushed and uncommitted changes, called out separately |

For "review my branch", check `gh pr view --json number,state`. Use "both"
only when `state` is `OPEN`. Otherwise review the current branch locally.
Only ask if the target is genuinely ambiguous (e.g. several candidate PRs).

For an explicitly scoped local review, stay within that scope. Use the supplied
starting state to separate earlier edits, including hunks in shared files. Use
local source and tests. Check remote metadata, discussion and CI only for PRs.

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
git diff --stat origin/<base>...<branch>
git diff origin/<base>...<branch>
git log --oneline origin/<base>..<branch>

# Local work beyond the PR (when its head is an ancestor of HEAD)
git log --oneline <headRefOid>..HEAD
git diff <headRefOid>..HEAD

# For any review that includes the working tree
git status --short --untracked-files=all
git diff HEAD            # staged and unstaged tracked changes
```

Read relevant untracked files separately; `git diff HEAD` omits them.
If local and PR histories diverged, compare each side from their merge base
and distinguish local changes from PR-only changes.

Read full files at the exact PR head with `git show <sha>:<path>` or fetch their
contents through the GitHub API at that SHA. If local refs are stale or absent,
verify the requested head remotely when in scope or disclose the limitation.
Never switch the user's working copy.

## 2. Choose review depth and reviewer

Use impact and uncertainty to choose depth in every review.

| Risk | Checklist |
|---|---|
| Simple, isolated change | Check affected behavior and tests and skip the checklist. |
| Moderate, interacting components | Read the relevant sections of the [checklist](references/review-checklist.md). |
| Complex or high-risk change | Read the full [checklist](references/review-checklist.md). |

If delegated, you are the independent reviewer. Review directly, never
delegate further, and return findings to the coordinator. Skip step 5.

If the launching prompt directly supplies an `external_phase_assignment`
object, you are the assigned specialist and the runner is the coordinator.
Follow `references/external-phase-v1.md` in the `orchestrate` skill without
starting that workflow. Do not delegate, restart intake or ask about the
workspace. Return the result JSON in place of the prose report.

For a standalone review, review simple and moderate changes directly.
Seek one independent review for complex or high-risk changes, unless the
user explicitly requests a single agent. When reviewing alone, go to step 3
and skip step 5. In the coordinated workflow, independent review is one phase
with one reviewer, including on a full workflow run.

When dispatching an independent review, the main chat inspects the complete
in-scope diff, including relevant new files, and selects one role.

- Use `high-risk-reviewer` for changes affecting concurrency, migrations,
  authentication or authorization (including access lists), payments,
  architecture, or similarly consequential breaking contracts.
- Use `reviewer` for all other changes that need independent review, including
  complex routine reviews and routine changes on a full workflow run.

Dispatch the selected read-only role with fresh context. Select `agent_type`
where available (including Copilot's `task` tool) or `subagent_type` in Claude
Code's `Agent` tool, and use `fork_turns="none"` when supported. Omit model and effort overrides. Request two passes in one
review, first for acceptance criteria and scope, then for correctness,
regressions and test quality. Tell the reviewer to work directly.

After repairs, check the risk of the full revised diff using the same rule.
If the risk classification is unchanged, reuse the reviewer to check the
fixes and their interactions. If the classification changes, select the role
again and dispatch it with fresh context to review the full revised diff.

If the required reviewer model cannot run, stop the review and dependent
work. Preserve completed findings and report the role, model if known, cause
and pending checks. Never switch roles or models or finish inline. This rule
applies throughout the review. If the role is missing and no required model
is at stake, use a fresh general-purpose subagent with this skill.

Give it everything it needs, since it has none of your context:

- Repo path and exact review target from step 1.
- The Git diff, or the exact commands and paths to retrieve it, including
  relevant new files and which local changes are in scope.
- Original requirements and acceptance criteria, including relevant PR or
  issue context. Point the reviewer to applicable repository instructions
  and give it access to the relevant source and tests. Do not prime it with
  implementation rationale or prior conclusions.
- The focus areas: correctness, production failure scenarios, security,
  data consistency, concurrency, performance, backward compatibility,
  architecture, unnecessary complexity, and meaningful missing tests.
- Ask it to return each finding with `file:line`, a concrete failure
  scenario, impact, a recommended fix, and a severity (Critical / High /
  Medium / Low) in descending order. Ask it to trace and verify code paths,
  distinguish confirmed defects from potential risks, and state explicitly
  when it found no actionable issues and what it could not verify.

Continue with steps 3–4 while it works. Collect the result before reporting.
For other failures or unavailable delegation, review directly and disclose
the limitation.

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

First compare each acceptance example with the actual behavior and tests.
Check for omissions and unintended extra behavior. Then assess the change
against the repository's standards and risks at the depth selected in step 2.
Use `verify` when inspecting the coverage and freshness of supplied evidence.
Only reproduce a check when it fits the read-only review scope. Report gaps and
leave any repairs to the existing workflow.
On a recheck, verify fixes against the original failure cases and inspect
their interactions with the rest of the diff.

1. **Correctness** — does it meet the requirements and acceptance criteria without regressions, including edge cases?
2. **Production failure scenarios** — timeouts, partial failure, retries, bad input, load, missing config, deploy/rollback.
3. **Security** — authz/authn, injection, secrets, PII, trust boundaries.
4. **Data consistency** — transactions, idempotency, migrations, invariants, dual writes.
5. **Concurrency** — races, shared mutable state, ordering, locking, async misuse.
6. **Backwards compatibility** — API/event/schema/config contracts, rolling deploys, old clients/data.
7. **Architecture** — fits repo layering and boundaries, right responsibility in the right place, coupling.
8. **Meaningful missing tests** — untested behaviour the change introduces or fixes.
9. **Performance** — excessive work, I/O, latency, or resource use under realistic loads.
10. **Design & maintainability** — unnecessary complexity, SOLID, DRY (without premature abstraction), and readability for the language/framework version actually used.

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

When the independent reviewer finishes, read its result once and combine it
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
| 🔴 **Critical** | Must fix before merge. Will cause an incident, data loss/corruption, security hole, or breaks consumers. | auth bypass, non-idempotent payment retry, destructive migration, removed field still consumed |
| 🟠 **High** | Should fix before merge. Likely bug or failure under realistic conditions. | unhandled timeout path, race on shared state, wrong transaction boundary, missing test for core new logic |
| 🟡 **Medium** | Fix soon. Real maintainability/robustness cost or a less likely failure. | layering violation, duplicated business rule, leaky abstraction, unclear error handling |
| 🔵 **Low** | Worth improving; limited impact if left. | misleading name obscuring a real constraint, localized unnecessary complexity |

Within a severity, put higher-confidence, wider-blast-radius and `[both]`
findings first. Give each finding a confidence (High / Medium / Low).
Low-confidence items belong under *Questions* unless the potential impact is
severe.

## 7. Report

For simple reviews, give the verdict, actionable findings and verification
limits directly. For larger reviews, use the structure below. Omit source
tags when reviewing alone. Number findings continuously
across severities so the user can refer to them ("fix 1–3").

```markdown
# Review: <PR, branch, or implementation>

**Scope:** <base>...<head> · <files> files · +<add>/−<del> · <what was reviewed lightly or skipped, if anything>
**Reviewers:** direct review / primary + independent reviewer / independent review unavailable
**Verdict:** <Request changes | Approve with comments | Approve> — <one sentence why>
**CI:** <passing / failing (which) / not available>

## Findings

### 🔴 Critical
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
- If there are no actionable issues, say so explicitly and describe any
  remaining verification limits. Never invent findings to fill the template.
