# Engineering workflow for Codex and GitHub Copilot CLI

Start a change with `$orchestrate` in Codex or `/orchestrate` in Copilot CLI.
The main chat asks one question at a time and recommends an answer. Once
the important decisions are settled, the orchestrator runs the work and
sends the result back for verification.

[Link the skills and roles](#link-when-ready) for either or both clients.
For Copilot, [choose models locally](copilot/README.md) before the first run.
The examples below use Codex syntax.

| Example request | What happens |
|---|---|
| “Add Norway to the country picker.” | Direct edit and focused check for a simple list entry. |
| “Allow longer display names.” | Interview → orchestrator → implementer → reviewer. |
| “Add support staff to the export allowlist.” | Interview → orchestrator → investigator → designer → planner → implementer → reviewer. Access rules warrant the full sequence even for a one-line diff. |
| `$grill-me Stress-test a proposal to expire unused credits. Interview only.` | Chat only. No implementation or files. |
| `$grill-with-docs Define order-line cancellation, then implement it.` | Interview with inline glossary updates and selective ADRs, then one handoff to the team. |
| `$orchestrate Help me add CSV export. Stop after the plan.` | Interview, investigation, design and plan. Implementation waits for a request to continue. |

Use `$investigate`, `$design`, `$plan` or `$pr-review` for a single phase.
`$implement` also routes nontrivial work through intake. Say “skip the
questions” to bypass the interview or “use the full workflow” to exercise
all five specialists. Only a request for documentation or `$grill-with-docs`
enables glossary and architecture decision record (ADR) updates.

Copilot uses slash commands such as `/investigate` and `/pr-review`. Its
`/plan` command starts the built-in plan mode. To run this workflow's
planning skill alone, ask “Use the plan skill to plan this change. Stop there.”

## Codex roles and costs

The main chat keeps its current model. The [agent files](agents/) select
models and reasoning effort for delegated work.

| Agent | Model | Effort | Responsibility |
|---|---|---|---|
| orchestrator | gpt-6.3-astra | persistent | Coordinate handoffs and resolve review findings |
| investigator | gpt-6-luna | high | Trace a focused question to evidence |
| designer | gpt-6.3-astra | medium | Resolve consequential design trade-offs |
| planner | gpt-6.3-astra | high | Sequence dependencies, rollout and acceptance checks |
| implementer | gpt-6.2-sol | medium | Change code and test behavior |
| reviewer | gpt-6.2-sol | high | Check scope, correctness and regressions independently |

Both delegated routes use Astra in [Persistent mode](https://learn.chatgpt.com/docs/long-running-work)
for orchestration. This can use more tokens even on small behavior changes.
Mechanical edits still skip the team. The full workflow also uses Astra for
design and gives the planner high effort to check dependencies, migration
order and failure cases.

For a standalone Astra plan, ask “Use the planner subagent to plan this change.”
The opening interview and a direct `$plan` run use the main chat's model.

Each additional agent uses tokens. To tune a role, edit its
`model` and `model_reasoning_effort` in
`agents/<role>.toml`. Check availability in your client. To inherit the
session's defaults, remove both fields. Read-only roles are instructed to
avoid edits. All roles inherit the parent's permission settings.

## Test before installing

Run `python3 -B -m unittest discover -s evals -v` with Python 3.11 or newer.
The tests use temporary homes to check link safety, compare the six
[Copilot profiles](copilot/agents/) with their Codex counterparts and
validate the Copilot settings example. They check skill discovery in each
installed CLI and role discovery and bundled model compatibility in Codex.
Discovery checks skip missing clients. The suite makes no model calls.
[Routing scenarios](evals/evals.json) exercise the actual conversation,
handoffs and stopping rules separately.

## Link when ready

From this checkout, preview each client you want, then apply a clear preview.
Codex is the default. Keep the checkout in place so the links stay valid.

| Client | Preview | Apply |
|---|---|---|
| Codex | `python3 scripts/link.py` | `python3 scripts/link.py --apply` |
| Copilot CLI | `python3 scripts/link.py --client copilot` | `python3 scripts/link.py --client copilot --apply` |

By default both clients share eight skill folders in `~/.agents/skills/`.
Codex uses TOML roles in `$CODEX_HOME/agents/` (default `~/.codex/agents/`).
Copilot uses Markdown roles in `$COPILOT_HOME/agents/` (default
`~/.copilot/agents/`). The helper checks for conflicts and directory
permissions before writing, never replaces files and leaves settings alone.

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
  [configure the six roles with `/subagents`](copilot/README.md) and try
  `/orchestrate Add a size limit to uploads.`

If a nesting limit blocks the orchestrator, the main chat dispatches the
same specialists directly. A required model failure stops the affected
assignment and dependent work. The response identifies the role, model
if known, cause and pending work.

## References

- [Codex subagents and model selection](https://learn.chatgpt.com/docs/agent-configuration/subagents) and [skill discovery](https://learn.chatgpt.com/docs/build-skills)
- [Matt Pocock's engineering skills](https://github.com/mattpocock/skills/tree/main/skills/engineering) for domain language, evidence-led debugging and testable changes
- [Superpowers](https://github.com/obra/superpowers) for scoped handoffs, fresh reviewers and verification after fixes
