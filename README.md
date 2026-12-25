# Engineering workflow for Codex, GitHub Copilot CLI and Claude Code

Start a change with `$orchestrate` in Codex or `/orchestrate` in Copilot CLI
or Claude Code.
The main chat asks one question at a time and recommends an answer. Once
the decisions are settled, it follows your [chosen workflow](#choose-how-to-work),
checks the result and reports back.

For a new change, `orchestrate` reuses any workspace selected by you or the
session, including one selected with `codex --worktree` or `copilot --worktree`.
Otherwise it asks whether to use the current checkout or create a separate
worktree on a new branch from local `main`. All phases and follow-up fixes use
the selected workspace. Read-only requests skip this question.

[Link the skills and roles](#link-when-ready) for each client you use.
For Claude Code, read the [setup notes](claude/README.md).
For Copilot, [choose models locally](copilot/README.md) before the first run.
The examples below use Codex syntax. Jump to the [practical usage guide](#practical-usage-guide)
for prompts you can copy or the [integration examples](#integration-contracts-and-examples)
for JSON fixtures.

| Example request | What happens with the autonomous default |
|---|---|
| “Add Norway to the country picker.” | Direct edit and focused check for a simple list entry. |
| “Allow longer display names.” | Interview → implementer → reviewer. |
| “Add support staff to the export allowlist.” | Interview → investigator → designer → planner → implementer → high-risk-reviewer. Access rules warrant the full sequence even for a one-line diff. |
| `$grill-me Stress-test a proposal to expire unused credits. Interview only.` | Chat only. No implementation or files. |
| `$grill-with-docs Define order-line cancellation, then implement it.` | Interview with inline glossary updates and selective ADRs, then direct specialist dispatch. |
| `$orchestrate Help me add CSV export. Stop after the plan.` | Interview, investigation, design and plan. Implementation waits for a request to continue. |
| “Finish it” after a completed code change | `finish-it` verifies and commits the task, publishes a feature branch and returns one PR link per affected repository. |
| “Merge the task PR” | `finish-it` uses the host's protected merge path and verifies the result. |
| “Clean up the worktree for the merged task” | `finish-it` verifies the merge and removes eligible local resources created by the workflow. |

Use `$investigate`, `$design`, `$plan` or `$pr-review` for a single phase.
`$implement` routes new behavior changes through intake unless you explicitly
request direct execution of an approved plan. Say “skip the
questions” to bypass the interview and use the current checkout unless
you specify another workspace. Say “use the full workflow” to exercise all
five phases. Only a request for documentation or `$grill-with-docs`
enables glossary and architecture decision record (ADR) updates.

Copilot uses slash commands such as `/investigate` and `/pr-review`. Its
`/plan` command starts the built-in plan mode. To run this workflow's
planning skill alone, ask “Use the plan skill to plan this change. Stop there.”

## Choose how to work

| Workflow | Good fit | When you review |
|---|---|---|
| Individual skills | Learning a codebase or controlling each assignment yourself | You start each step and request review separately. |
| `$orchestrate supervised` | Changes to permissions, migrations or unfamiliar systems | Approve each phase before the next starts, including any repairs. |
| `$orchestrate balanced` | Most workplace Jira tickets | Approve the plan before edits, then inspect the verified and reviewed diff. |
| `$orchestrate autonomous` | Familiar tasks with clear acceptance criteria | Inspect the result after the risk-based workflow finishes. |

These are instructions for the agent. Your client's tool permissions still
apply. The examples use Codex syntax. For Copilot CLI, use a slash, for
example `/orchestrate balanced`.

### Set a personal default for a work repository

Run this once in your local clone of each work repository.

```sh
git config --local skills.orchestrationMode balanced
```

Now start a ticket with `$orchestrate APP-123 Fix display name validation`.
The skill reads your preference from local Git config. It applies to all
branches and linked worktrees of this clone. It changes no tracked files
and stays out of commits and PRs. A fresh clone needs its own setting.

To check or remove your preference, run the corresponding command.

```sh
git config --local --get skills.orchestrationMode
git config --local --unset skills.orchestrationMode
```

### How the agent chooses a mode

An explicit mode wins for the task. Follow-ups keep that choice. For new
tasks without an explicit mode, the agent checks your clone's preference,
then the project's `AGENTS.md` default, then falls back to **autonomous**.
Mandatory project approvals still apply. Teams that want a shared default
can add `Default orchestration mode is balanced.` to `AGENTS.md`.

“Skip the questions” leaves approval pauses in place. “Stop
after planning” ends the request at the plan in every mode. Choosing a mode
never authorizes a commit, push, PR or merge.

### Work a Jira ticket in balanced mode

Start on your ticket branch. Include the relevant Jira details so the agent
can check the result against the ticket.

```text
$orchestrate balanced Use this checkout for APP-123.
Raise the display name limit from 30 to 60 characters.
Accept 60, reject 61 and keep rejecting empty names.
```

Review the proposed scope, affected files and tests. Ask for revisions or
continue in the same conversation.

```text
I approve this plan. Implement it and continue through independent review.
```

The agent implements, verifies, gets independent review, fixes confirmed
issues in scope and rechecks the result. Inspect the complete diff yourself,
try the boundary cases and check any reported gaps. When ready, use
`$finish-it commit only` for a local commit or `$finish-it` to
[publish a PR](#finish-a-task).

### Approve each phase or delegate the full change

For a sensitive ticket, supervised mode runs investigation, design,
planning, implementation with verification, and independent review. At each pause, review the
evidence and approve the next step or ask for a revision.

```text
$orchestrate supervised Let support staff export names and emails.
Preserve all other access rules. Include tests for denied roles.
```

For a familiar fix, autonomous mode lets the agent choose the steps based
on risk. It can still ask about missing requirements or report a blocker.

```text
$orchestrate autonomous Fix the regression that rejects a 30-character
display name. Keep the current limit and all other validation rules.
```

### Run individual skills yourself

Send each prompt separately. Review the answer before moving on. Add
`$design` before planning when you need to compare approaches.

```text
$investigate Trace APP-123 display name validation and its tests. No edits.
$plan Plan the increase to 60 characters and include boundary checks.
$implement I approve the plan above. Apply it directly without orchestration.
$verify Check empty, 60-character and 61-character names.
```

For a fresh perspective, open a new conversation in the same checkout and
include the original ticket criteria.

```text
$pr-review Review the APP-123 branch and all local changes, including new
files. Names of 1–60 characters should pass the length check. Report only.
```

Decide which findings to address, rerun affected checks and review the
final diff yourself before publishing.

## Practical usage guide

Open a fresh session in the project you want to work on. If a skill is
missing from `/skills` in Codex or `/skills list` in Copilot CLI,
[upgrade your installation](#upgrade-an-existing-install). For the seven
skills below, replace the leading `$` with `/` in Copilot CLI.

### Choose a skill

| When you need to… | Try this prompt |
|---|---|
| [Find gaps in a repository](#audit-a-repository) | `$project-audit Prioritize up to five improvements to how agents build, test and run this project. Cite evidence and give an acceptance check for each.` |
| [Decide who owns a behavior](#review-an-architecture-boundary) | `$architecture-review Should scheduling or publishing own retries? Trace callers and tests. Explain what would break if we moved the decision.` |
| [Trim project instructions](#simplify-project-instructions) | `$simplify-instructions Compare root and nested AGENTS.md files with CI. Show proposed edits, preserve local exceptions and flag rules that lack enforcement.` |
| [Teach agents a user journey](#teach-an-agent-to-verify-an-app) | `$create-verification Preview a personal skill for saving and reopening a note and looking up a missing note. Show setup, expected results and cleanup.` |
| [Check a change now](#verify-a-behavior) | `$verify Check CSV export with zero rows and with the name Søren. Report the actual headers and whether the name survives a round trip.` |
| [Prevent a repeat mistake](#prevent-a-recurring-mistake) | `$correct Look for hardcoded colors in recent UI changes. Propose a check that catches new literals in components and allows them in token definitions.` |
| [Check an existing recipe](#maintain-verification-recipes) | `$maintain-verification Check verify-notes-cli for stale commands after the CLI changes. Inspect source only and propose targeted repairs.` |

### Take an audit finding through review

Run the audit prompt above. Pick one finding and copy its exact ID into
the next prompt. For a dependency question, use the following in the same
conversation.

```text
$architecture-review Review finding <finding-id> from the audit.
Check it against the current code. Show the smallest useful change,
one case it should reject and one it should allow. Stop at the proposal.
```

For an instruction conflict, use `$simplify-instructions` instead. For a
recurring defect, use `$correct` with a failing example or review comment.
These reviews leave the checkout unchanged. If you accept a proposal,
name the scope and where to stop.

```text
$orchestrate Implement the selected proposal for <finding-id> in <approved paths>.
Reuse this worktree and carry forward the acceptance checks. Use $verify
to check both cases after the last edit. Get independent review, resolve
findings and report anything unverified. Stop before committing.
```

### Work from a GitHub issue

When the issue already defines the change, start here. Replace the example
issue number with yours.

```text
$orchestrate Implement issue #123. Skip the questions and use the issue's
acceptance criteria as the scope. Reuse the current worktree. Choose the
workflow depth based on risk. Use the project's verification recipe if
available. Report observed results for each criterion, get independent
review and resolve findings. Stop before committing.
```

After reviewing the results, use `$finish-it commit only` for a local commit
or `$finish-it` to publish a PR. Use `$finish-it merge` when you're ready to
[merge the task PR](#finish-a-task).

### Make a check reusable

Use `$verify` directly for a one-off question. For a journey you'll repeat,
try the notes example from the table with your own app's actions.

1. Review the `$create-verification` preview, including the commands, data
   it will touch and destination. Approve creation if it looks right.
   The personal default is `~/.agents/skills/verify-<project>/`. Creating
   the recipe leaves journeys unverified until someone runs them.
2. Start a fresh session in the app. Use the generated skill name and a
   journey ID from its `features.json`. For the [notes example](create-verification/fixtures/features.json),
   the prompt would look like this.

   ```text
   $verify-notes-cli Run add-and-read-note using isolated data. Confirm
   that a separate read returns "Pack lunch" and clean up the test data.
   ```

3. After a CLI change, use `$maintain-verification` to compare the recipe
   with the supported commands. Authorize live checks separately if needed.
   If the supported command still returns the expected note, approve a
   scoped recipe repair and rerun the journey. If the app loses the note,
   keep the expectation and investigate the product failure.

### Review a weekly update

Open the [weekly digest](#weekly-upstream-digest) and pick a mapping to
review. In a clean skills checkout separate from your installed links,
follow the [upstream setup instructions](upstream/review.md) and supply
the digest and mirror paths with your request.

```text
Review the grill-me mapping from this digest using upstream/review.md.
Compare upstream changes with our local interview behavior. Recommend
whether to take, adapt, skip or defer the change. Stop at the preview.
```

### Integration contracts and examples

| Data | How to get it | Version 1 documentation | Example JSON |
|---|---|---|---|
| Audit findings | `$project-audit Return version 1 JSON with request ID audit-42.` | [Audit report](project-audit/references/report-v1.md) | [Complete](project-audit/fixtures/complete.json) · [Partial](project-audit/fixtures/partial.json) · [Empty](project-audit/fixtures/empty.json) |
| Available journeys | Read the generated recipe's `features.json`. | [Feature map](create-verification/references/feature-map-v1.md) | [Notes CLI](create-verification/fixtures/features.json) |
| Observed results | Ask `$verify` for a version 1 run record and specify an evidence directory. | [Run record](verify/references/run-v1.md) | [Run with evidence](verify/fixtures/run.json) |
| Phase results for an external runner | Launch a phase with an assignment. See [the runner guide](orchestrate/references/external-runner-guide.md). | [Phase contract](orchestrate/references/external-phase-v1.md) | [Golden cases](orchestrate/fixtures/external-v1/manifest.json) |
| Upstream changes | Add `--json` to the local checker or download `report.json` from the [weekly digest](#weekly-upstream-digest). | [Upstream report](#check-upstream-skills) | [Comparison](upstream/report-v1.example.json) |

A program can also run investigation, design, planning, implementation, repair
and review as separate sessions. It supplies a JSON assignment in each
launching prompt and validates the JSON result before moving on. This is
opt-in, and sessions without an assignment behave as before. The
[external runner guide](orchestrate/references/external-runner-guide.md)
covers launch, approvals, validation and compatibility.

## Audit a repository

Open a session in the checkout and ask for a repository audit. In Codex use
`$project-audit`. In Copilot CLI use `/project-audit`. Add a repository-relative
path to narrow the audit, for example `Audit services/billing only`.
The audit works from local files, checks for existing protections and returns
a short list of improvements with evidence and acceptance checks. Issue
history is optional. The checkout stays read-only.

For a machine-readable reply, add `Return version 1 JSON with request ID audit-42`.
The [audit report contract](project-audit/references/report-v1.md) defines the
fields and links to example payloads.

## Review an architecture boundary

Use `$architecture-review` in Codex or `/architecture-review` in Copilot CLI.
Name a dependency, recurring workaround or ownership question, or supply one
audit finding and its ID. The [skill](architecture-review/SKILL.md) traces the
path through callers, tests and the build and recommends a scoped change only
when the evidence supports it. Reviews stay read-only. To take a proposal
forward, explicitly select it and state where the workflow should stop.
`orchestrate` carries the scope, acceptance checks and finding ID forward.

## Simplify project instructions

Use `$simplify-instructions` in Codex or `/simplify-instructions` in Copilot
CLI. Name a project, path or audit finding. The [skill](simplify-instructions/SKILL.md)
compares applicable instructions with executable checks, proposes edits with
evidence and preserves local exceptions and their rationale. The proposal is
read-only. Explicitly approve a proposal and its files to take it through
`orchestrate`. For a local-only profile, personal edits require an approved
local override outside the repository and stay out of commits and publication.

## Teach an agent to verify an app

[Install the workflow skills](#link-when-ready), then start a fresh session in
any app checkout. Use `$create-verification` in Codex or
`/create-verification` in Copilot CLI. For example, ask it to map the CLI's
save-and-reload journey and preview a personal verification skill. The
[creation skill](create-verification/SKILL.md) uses existing project drivers,
previews setup and cleanup, and records what to observe. Approve the preview
before creating `verify-<project>`. An authorized demo keeps its run evidence
outside the generated skill.

The helper requires Python 3.11 or newer. You can preview a reviewed
[feature map](create-verification/fixtures/features.json) from a path outside
this checkout. Supply physical paths if a directory has an alias, such as
`/private/tmp` for `/tmp` on macOS. Output paths reject symlinks.

```sh
python3 /path/to/skills/create-verification/scripts/generate.py \
  /path/to/reviewed-features.json --repo /path/to/project
```

Append `--apply` only after reviewing the map and output. A matching repeat
leaves files untouched. Any differing output is a conflict that you can
resolve by reviewing and editing the existing recipe directly.
If publication stops partway through, inspect the reported output directory.
Move the entire directory somewhere outside the client skills directories to
preserve its contents, then rerun the preview and apply.
The default personal preview also checks for an existing recipe in the
native Codex and Copilot skills directories, including configured client
homes. For an explicit destination, check your client's discovery order
for another recipe with the same name before applying.

| Scope | Discovery path |
|---|---|
| Personal default | `~/.agents/skills` outside the work repo for both default clients |
| Personal with a custom client location | Pass `--skills-dir` with the directory your client scans. For custom Copilot homes, use `$COPILOT_HOME/skills`. If using Codex's legacy layout, select `$CODEX_HOME/skills`. |
| Explicit team scope | Pass `--team` for `<project>/.agents/skills`. |

Start a new session in the app checkout and check `/skills` in Codex or
`/skills list` in Copilot CLI. Invoke `$verify-<project>` or
`/verify-<project>` with a journey ID.

## Maintain verification recipes

Use `$maintain-verification` in Codex or `/maintain-verification` in Copilot CLI
with an existing recipe and a checkout. Ask for the whole map or name a changed
area, such as “Check `verify-notes` for drift in note sharing.” The
[skill](maintain-verification/SKILL.md) checks source by default. Authorize live
checks if you want fresh observations, and explicitly approve any scoped
repair before files change. An agent still traces the entry points and judges
whether a mismatch comes from the recipe, the product or its setup. Live runs
need the project's drivers and prerequisites. Evidence involving manual
interactions needs someone to perform and record them.

## Verify a behavior

Run `$verify` in Codex or `/verify` in Copilot CLI with a behavior or exact
test ID. The skill maps the expected observation to an existing check,
runs it within the authorized scope and reports what happened. For a
structured handoff, request the [version 1 run record](verify/references/run-v1.md)
and name where to retain its evidence.

## Prevent a recurring mistake

Use `$correct` in Codex or `/correct` in Copilot CLI. Describe what should
happen and optionally point to a review comment, diff or failing test. You
can also ask it to look for recurring mistakes in local history. The
[skill](correct/SKILL.md) returns a read-only proposal with concrete cases
and a verification command. To implement, select the correction and request
the workflow endpoint. The workflow checks the original mistake and a valid
case, uses `verify` for the fixed result and preserves independent review.

## Finish a task

Once the change is ready, say **“finish it”**, use `$finish-it` in Codex or
`/finish-it` in Copilot CLI. [Finish it](finish-it/SKILL.md) uses the task
workspace, verifies and commits only task changes, and pushes a feature ref.
It opens or updates a PR for each affected repository and stops with the
links. Use `$finish-it commit only` for a local commit.

Use `$finish-it merge` or say “land the task PR” to use the host's merge
rules. Automatic cleanup applies only to merges performed and confirmed
during that request. For an earlier or externally completed merge, use
`$finish-it cleanup` or say “clean up the merged task”. Cleanup requires a
verified merge and evidence that the workflow created the eligible local
worktree or branch. It preserves active, session-managed and pre-existing
workspaces. Say “merge and keep the worktree” to preserve the task workspace
even after a successful merge.
The host handles linked issue automation.

## Codex roles and costs

Use the Codex model picker or `/model` in either CLI to choose the session
model and effort for the interview and orchestration. The
[Codex agent files](agents/) specify models and effort for six roles.
Copilot uses [local per-role settings](copilot/README.md). Claude Code has
[its own role files](claude/README.md).

| Agent | Model | Effort | Responsibility |
|---|---|---|---|
| investigator | gpt-6-luna | high | Trace a focused question to evidence |
| designer | gpt-6.3-astra | medium | Resolve consequential design trade-offs |
| planner | gpt-6.3-astra | high | Sequence dependencies, rollout and acceptance checks |
| implementer | gpt-6.2-sol | medium | Change code and test behavior |
| reviewer | gpt-6.2-sol | high | Independently review routine changes, including complex ones |
| high-risk-reviewer | gpt-6.3-astra | high | Independently review changes with high production risk |

The main chat selects one role for the independent review phase based on
the complete in-scope diff. See [review depth and role selection](pr-review/SKILL.md#2-choose-review-depth-and-reviewer).

Each specialist run uses tokens. Higher session effort can also increase
cost, including on small changes. Autonomous mechanical edits skip the team.

For a standalone Astra plan, ask “Use the planner subagent to plan this change.”
The opening interview and a direct `$plan` run use the main chat's model.

To tune an installed Codex role, edit `model` and `model_reasoning_effort`
in `$CODEX_HOME/agents/<role>.toml`. Check availability in your client.
Removing both fields uses the session defaults. All roles inherit the
parent's permission settings.

## Check upstream skills

The [inventory](upstream/inventory.md) records the initial review and
attributions for Matt Pocock's skills and Lauren Tan's pstack. The
[manifest](upstream/manifest.json) pins the discovery catalog and each
mapping's reviewed commit separately. An adapted mapping can track a skill
and its upstream dependencies together. A watch-only mapping has no local
destination. Personal mappings identify local skills without an upstream
review. Use unchanged mode for an upstream copy.

Supply local bare Git repositories with the manifest refs and reviewed
commits available. Keep the upstream repositories outside this checkout.
Run this command from the skills repository.

```sh
python3 -B scripts/check_upstream.py \
  --repo matt=/path/to/matt.git --repo pstack=/path/to/cursor-plugins.git
```

Append `--json` to print the [version 1 report](upstream/report-v1.example.json).
The checker pins each current ref once and compares Git trees, including
reference files, scripts and file modes. The discovery report identifies new
skills, exact moves and deletions. A move requires an identical full tree
under exactly one removed path and one new path. Ambiguous or edited moves
appear as deletions and new skills. A null reviewed commit requests a first
review. Only paths inside each source's catalog root are compared.

The report gives per-source discovery revisions, per-mapping review
revisions and the local checkout revision. Its local status compares raw
working-copy bytes and modes to local `HEAD`, including untracked files inside
the skill directory. The checker skips Git filters so it can inspect files
without running configured filter commands. Line-ending conversion such as
`core.autocrlf` can therefore appear as a local edit. Use `--local-root` to
inspect a different skills checkout.
A report with source, mapping or local errors exits with status 1 and still
includes successful comparisons. Invalid manifest or command input exits
with status 2. Identical inputs produce identical output. Checking reads
only local repositories and leaves the manifest and installed skills alone.

The JSON report uses `version: 1`, `localSha`, `sources`, `mappings` and
`errors`. A source row gives `newSkills` with pinned tree URLs and Git tree
IDs (`treeOid`), `movedSkills` with old and new paths, and `deletedSkills` as paths.
`commitTime` comes from the pinned current commit. Each mapping gives the
upstream and local paths, its tracking mode, and a `directories` array with
skill-relative file changes. Change rows use `added`, `modified` or `deleted`
with nullable old and new Git modes and object IDs.

The mapping status is `unchanged`, `changed`, `first-review`, `moved`,
`deleted`, `missing`, `skipped`, `personal` or `error`. A skipped row
records its exact source revision in `skippedSha` and retains its reviewed
base. Directory status identifies
`unchanged`, `changed`, `moved`, `deleted` or `missing`, and only moved
rows include `movedTo`. Local status is `clean`, `edited`, `missing`,
`not-applicable` or `error`. Unavailable or inapplicable revision fields,
comparison links, local destinations and commit times are JSON null.
Check the top-level errors array for records with `scope`, `id` and
`message` before acting on an incomplete comparison.

### Weekly upstream digest

The **Upstream skills digest** workflow runs on the default branch on Mondays
at 06:23 UTC. Run the same check from this checkout with Python 3.11 or later.

```sh
digest_dir=$(mktemp -d)
python3 -B scripts/upstream_digest.py check --output "$digest_dir"
```

The command fetches the two public manifest sources into temporary bare Git
repositories and writes `report.json` and `summary.md` to a new or empty output
directory.
It exits with status 1 after writing the files if any comparison failed.

Open **Actions → Upstream skills digest** and select a run to read the summary
and download **upstream-report** under **Artifacts**. The workflow updates its
digest issue when the review findings change, reopening a closed digest if
needed. A clean check or identical findings leave the issue as it is. A source
failure appears alongside successful findings before the workflow reports
failure.

To retry the upstream fetches, choose **Re-run all jobs** on a failed run or
choose **Run workflow** on the default branch for a fresh run. To pause both
scheduled and manual runs, choose **Disable workflow** in the workflow menu.
To stop only the weekly schedule, remove the `schedule` trigger from the
[workflow file](.github/workflows/upstream-digest.yml).

### Review and adopt upstream changes

Use the [upstream review workflow](upstream/review.md) to compare upstream
changes with local behavior, prepare an adaptation, and stage a verified
proposal for one PR.

## Test before installing

Run `python3 -B -m unittest discover -s evals -v` with Python 3.11 or newer.
The tests use temporary homes to check install and upgrade safety, compare
the six [Copilot profiles](copilot/agents/) with their Codex counterparts
and validate the Copilot settings example. They also check the skills and tool
limits in the [Claude Code agents](claude/agents/). They check skill discovery in each
installed CLI and role discovery and bundled model compatibility in Codex.
Discovery checks skip missing clients. The suite makes no model calls.
Use the [disposable workflow trials](evals/README.md) to exercise the actual
conversation, handoffs and stopping rules.

When adding a shipped skill, create a top-level directory with a `SKILL.md`
whose frontmatter name matches its directory, and add the name to
`SHIPPED_SKILLS` in [the installer](scripts/link.py). Keep skill references
with their skill. Reference validation covers inline links, link definitions
with destinations on the same or next line, and ATX heading anchors. It skips
code spans, indented code and fenced code, including quoted fences. Validation
treats four-space-indented list continuations as code. Place checked links
outside those continuations.
Put trial source fixtures under `evals/fixtures/` and upstream checkouts
outside this repository. Keep distributable report examples with their
skill. Run the offline suite and add a trial when the skill introduces a new
routing or handoff rule.

## Link when ready

From this checkout, preview each client you want, then apply a clear preview.
Codex is the default. Keep the checkout in place so the links stay valid.

| Client | Preview | Apply |
|---|---|---|
| Codex | `python3 scripts/link.py` | `python3 scripts/link.py --apply` |
| Copilot CLI | `python3 scripts/link.py --client copilot` | `python3 scripts/link.py --client copilot --apply` |
| Claude Code | `python3 scripts/link.py --client claude` | `python3 scripts/link.py --client claude --apply` |

By default Codex and Copilot share the shipped skill folders through symlinks in
`~/.agents/skills/`. Codex [requires regular TOML files](https://github.com/openai/codex/pull/39299)
for role dispatch, so the helper copies them to `$CODEX_HOME/agents/`
(default `~/.codex/agents/`). Copilot links Markdown profiles in
`$COPILOT_HOME/agents/` (default `~/.copilot/agents/`). For Claude Code, the helper
links skills in `$CLAUDE_CONFIG_DIR/skills/` and copies agents to
`$CLAUDE_CONFIG_DIR/agents/` (default `~/.claude/`). The helper checks for
conflicts and directory permissions before writing.

Existing skills in `$COPILOT_HOME/skills/` take priority over shared skills.
When `$COPILOT_HOME` points away from `~/.copilot`, the helper links skills
in `$COPILOT_HOME/skills/` because Copilot can skip the shared directory.
If a skill is installed only in the older `$CODEX_HOME/skills/` directory,
Copilot gets a link in its own skills directory to avoid a duplicate in Codex.

If the selected client already sees your own `grill-with-docs`, add
`--skip-skill grill-with-docs` to both commands to keep using that version.
Its interview and documentation rules will apply. To use this checkout's
version instead, compare the two and move the old copy outside the scanned
skill directories before linking.

For automatic routing, merge [AGENTS.md.example](AGENTS.md.example) into
the relevant project's `AGENTS.md`. The helper leaves project instructions
alone. Start a fresh session in that project.

- In Codex, check `/skills` and try `$orchestrate Add a size limit to uploads.`
  Use `/subagents` to inspect the team after the interview.
- In Copilot, check `/skills list` and `/agent`, then
  [configure the six roles with `/subagents`](copilot/README.md), then try
  `/orchestrate Add a size limit to uploads.`
- In Claude Code, check `/skills`, then try
  `/orchestrate Add a size limit to uploads.`

A required model failure stops the affected assignment and dependent work.
The response identifies the role, model if known, cause and pending work.

### Upgrade an existing install

Preview and apply for each installed client to link the new shipped skills
and install `high-risk-reviewer`.
The helper also converts direct Codex role symlinks from this checkout to
regular copies and retires this checkout's obsolete coordinator links. Merge
the updated example into each project's `AGENTS.md` where you copied the old
routing rules, and update [local Copilot settings](copilot/README.md#set-up-a-session)
if you use that client. Start a fresh session and check the six roles.

Identical Codex copies are reused. For a differing copy, compare it with the
checkout and keep a backup outside the agents directory. To refresh it,
move the installed file out of that directory and rerun the preview and
apply. Reapply any personal choices to the refreshed file.

## References

- [Codex subagents and model selection](https://learn.chatgpt.com/docs/agent-configuration/subagents) and [skill discovery](https://learn.chatgpt.com/docs/build-skills)
- [Matt Pocock's engineering skills](https://github.com/mattpocock/skills/tree/main/skills/engineering) for domain language, evidence-led debugging and testable changes
- [Superpowers](https://github.com/obra/superpowers) for scoped handoffs, fresh reviewers and verification after fixes
