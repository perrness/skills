# Choosing Copilot CLI models

[Link Copilot CLI](../README.md#link-when-ready) on each Mac. The six
[profiles](agents/) carry the same instructions as the Codex roles and
opt into repository instructions such as `AGENTS.md`. Model and effort
choices stay local to each machine. The installer leaves settings alone.

## Set up a session

1. Start `copilot` in the project. Check the shipped skills with `/skills list`
   and browse the six roles with `/agent`.
2. Pick an explicit session model and effort with `/model` for the main
   chat's interview and orchestration. With Auto, subagents
   inherit the resolved session model even when you chose separate models.
   Decline offers to retry in Auto after a rate limit.
3. Use `/subagents` to configure the roles. For the recommended setup, choose
   GPT-6.2 Sol (`gpt-6.2-sol`) for `reviewer` and GPT-6.3 Astra
   (`gpt-6.3-astra`) for `high-risk-reviewer`. Set both to **high** reasoning
   effort and **required** model enforcement if your version offers it.
   Check which models your account and organization allow.
4. Open `$COPILOT_HOME/settings.json` (normally `~/.copilot/settings.json`).
   Keep the top-level `"continueOnAutoMode": false` default. Enabling it can
   silently switch to Auto after a rate limit. Under `subagents.agents`,
   verify the two reviewer model IDs and `"effortLevel": "high"` for both.
   Ensure all six roles have `"modelPolicy": "required"`. You can merge
   the recommended entries from [settings.example.json](settings.example.json)
   into your local settings and customize the model and effort for each role.
   Run `copilot config subagents.agents` to verify all six entries. Reopen
   Copilot, confirm the session uses an explicit model and check the saved
   choices in `/subagents`.
5. Try `/orchestrate Add a size limit to uploads. Stop after planning.`
   Expect the main chat to interview you and then dispatch investigation,
   design and planning directly. If a required model cannot run, the workflow
   stops that assignment and dependent work, keeps completed results and
   reports what remains.

When upgrading, preview and apply the installer again to link `finish-it`
and `high-risk-reviewer` and retire the old coordinator link from this checkout.
Merge the updated project routing rules where you copied them. In your local
settings, change the prior Opus `reviewer` entry to `gpt-6.2-sol` and add
`high-risk-reviewer` with `gpt-6.3-astra`. Use high effort and required
model enforcement for both, as shown in [settings.example.json](settings.example.json).
Remove the obsolete `subagents.agents.orchestrator` entry if present.
[Upgrade steps](../README.md#upgrade-an-existing-install)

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
`agentMetrics.<role>.modelMetrics` in `$usage_dir/usage.json` with the
configured models. Expect the first four specialist phases and one
independent review by `reviewer` for this routine change. A high-risk trial
would use `high-risk-reviewer` for its review phase.

A skill can run in the main chat. To test a single role, ask “Use the
investigator subagent to trace the display-name limit. Investigation only.”

## Tune for quality

For the session, try Astra for tracking constraints across phases. Test
whether it honors a plan-only stop and resumes at the right phase after a
fix. Higher effort and extra specialist runs can increase cost and latency.
Try Opus for weighing competing explanations and designs, and Sol for
focused edits and tests.
Test the two review roles against changes that match their assigned risk.

| Role | Starting model | What to test |
|---|---|---|
| investigator | Claude Opus 5.5 | Trace a failure across callers. Can it disprove a tempting explanation with source and test evidence? |
| designer | Claude Opus 5.5 | Weigh competing API contracts. Does the proposal keep a deployed client working and define failure behavior? |
| planner | GPT-6.3 Astra | Order a migration. Can each step be verified and rolled back safely with two app versions running? |
| implementer | GPT-6.2 Sol | Make a scoped fix. Does a regression test fail before the fix and pass after it while unrelated edits survive? |
| reviewer | GPT-6.2 Sol | Can it identify a seeded regression in a routine change with file and line evidence? |
| high-risk-reviewer | GPT-6.3 Astra | Can it trace an authorization, concurrency or migration failure to a concrete scenario? |

Compare one role at a time using the same checkout, brief and checks in
fresh sessions. Try GPT-6.3 Astra for implementation on a demanding change.
Keep the choice that meets more acceptance criteria consistently. Use the
[disposable workflow trials](../evals/README.md) to check handoffs and stopping rules.
Consult GitHub's [model comparison](https://docs.github.com/en/copilot/reference/ai-models/model-comparison)
and [CLI best practices](https://docs.github.com/en/copilot/how-tos/copilot-cli/cli-best-practices)
when the available models change.
