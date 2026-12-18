# Choosing Copilot CLI models

[Link Copilot CLI](../README.md#link-when-ready) on each Mac. The six
[profiles](agents/) carry the same instructions as the Codex roles and
opt into repository instructions such as `AGENTS.md`. Model and effort
choices stay local to each machine. The installer leaves settings alone.

## Set up a session

1. Start `copilot` in the project. Check the eight skills with `/skills list`
   and browse the six roles with `/agent`. Stay in the main chat for intake.
2. Pick an explicit session model with `/model`. With Auto, subagents
   inherit the resolved session model even when you chose separate models.
   Decline offers to retry in Auto after a rate limit.
3. Use `/subagents` to choose a model and reasoning effort for each role.
   Set model enforcement to **required** if your version offers that choice.
   Check which options your account and organization allow. Start at high
   effort and try the highest supported level when quality matters more than
   cost or latency.
4. Open `$COPILOT_HOME/settings.json` (normally `~/.copilot/settings.json`).
   Keep the top-level `"continueOnAutoMode": false` default. Enabling it can
   silently switch to Auto after a rate limit. Under `subagents.agents`,
   ensure each role saved by `/subagents` has `"modelPolicy": "required"`.
   Keep your chosen `model`, `effortLevel` and other settings. For missing
   roles, merge the corresponding entries from
   [settings.example.json](settings.example.json) using models your account
   can access. In a terminal, run `copilot config subagents.agents` to verify
   all six entries. Reopen Copilot, confirm the session uses an explicit
   model and check each locked choice in `/subagents`. To change a locked
   model, edit its local entry.
5. Try `/orchestrate Add a size limit to uploads. Stop after planning.`
   Expect an interview, then investigation, design and planning. The main
   chat can dispatch the same specialists if the orchestrator hits a nesting
   limit. If a required model cannot run, the workflow stops that assignment
   and dependent work, keeps completed results and reports what remains.

See GitHub's [CLI commands and agent selection](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference)
and [per-agent settings](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-config-dir-reference).

## Check which models ran

This optional live trial uses model credits. In a disposable project with a
display-name validator, check `copilot --help` for `--usage-output-file`.
If available, start a session with a fresh output path outside the repository.

```sh
usage_dir="$(mktemp -d)" && copilot --usage-output-file "$usage_dir/usage.json"
```

Confirm the explicit session model and try `/orchestrate Use the full workflow
to raise the display-name limit from 30 to 60 characters. Implement and review
it.` After the session ends, compare the model IDs under each role's
`agentMetrics.<role>.modelMetrics` in `$usage_dir/usage.json` with the six
configured models. A missing role has no recorded run. Investigate missing
or unexpected models before relying on the setup.

A skill can run in the main chat. To test a single role, ask “Use the
investigator subagent to trace the display-name limit. Investigation only.”

## Tune for quality

The example favors careful work even when it takes longer or costs more.
Start with Astra for tracking constraints across phases, Opus for weighing
competing explanations and designs, and Sol for focused edits and tests.
Use a different model family for review to get a fresh reading of the diff.
Test these choices against real changes on your team.

| Role | Starting model | What to test |
|---|---|---|
| orchestrator | GPT-6.3 Astra | Track the brief through several handoffs. Does it honor a plan-only stop and resume at the right phase after a fix? |
| investigator | Claude Opus 5.5 | Trace a failure across callers. Can it disprove a tempting explanation with source and test evidence? |
| designer | Claude Opus 5.5 | Weigh competing API contracts. Does the proposal keep a deployed client working and define failure behavior? |
| planner | GPT-6.3 Astra | Order a migration. Can each step be verified and rolled back safely with two app versions running? |
| implementer | GPT-6.2 Sol | Make a scoped fix. Does a regression test fail before the fix and pass after it while unrelated edits survive? |
| reviewer | Claude Opus 5.5 | Can it identify a seeded regression with file and line evidence and avoid false positives? |

Compare one role at a time using the same checkout, brief and checks in
fresh sessions. Try GPT-6.3 Astra for implementation on a demanding change.
Keep the choice that meets more acceptance criteria consistently. Use the
[routing scenarios](../evals/evals.json) to check handoffs and refusals.
Consult GitHub's [model comparison](https://docs.github.com/en/copilot/reference/ai-models/model-comparison)
and [CLI best practices](https://docs.github.com/en/copilot/how-tos/copilot-cli/cli-best-practices)
when the available models change.
