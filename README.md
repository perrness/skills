# Codex engineering workflow

Start a change with `$orchestrate`. The main chat asks one question at a
time and recommends an answer. Once the important decisions are settled,
the orchestrator runs the work and sends the result back for verification.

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

## Roles and costs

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
The tests create temporary homes, exercise symlink safety and use the local
Codex CLI's debug commands to check discovery and bundled model compatibility.
They make no model calls. The discovery test skips if Codex is missing.
[Routing scenarios](evals/evals.json) exercise the actual conversation,
handoffs and stopping rules separately.

## Link when ready

From this checkout, run `python3 scripts/link.py` to preview. It checks both
the current skill directory and older installs in `$CODEX_HOME/skills`.
The helper stops on conflicts and never replaces an existing installation.

If you already have `grill-with-docs`, add `--skip-skill grill-with-docs` to
both the preview and apply commands to keep using your installed version.
Its interview and documentation rules will apply. To use this checkout's
version instead, compare the two and move the old copy outside the scanned
skill directories before linking.

When the preview is clear, `python3 scripts/link.py --apply` links the skill
folders into `~/.agents/skills/` and individual role files into
`$CODEX_HOME/agents/` (normally `~/.codex/agents/`). Keep this checkout in
place. No global config changes are needed for the default Codex settings.

For automatic routing, merge [AGENTS.md.example](AGENTS.md.example) into
the relevant project's `AGENTS.md`. The helper leaves project instructions
alone. Start a fresh session, check `/skills`, and try
`$orchestrate Add a size limit to uploads.` Use `/subagents` in the CLI to
inspect the team after the interview. If nested dispatch is unavailable,
the main chat coordinates the remaining specialists directly.

## References

- [Codex subagents and model selection](https://learn.chatgpt.com/docs/agent-configuration/subagents) and [skill discovery](https://learn.chatgpt.com/docs/build-skills)
- [Matt Pocock's engineering skills](https://github.com/mattpocock/skills/tree/main/skills/engineering) for domain language, evidence-led debugging and testable changes
- [Superpowers](https://github.com/obra/superpowers) for scoped handoffs, fresh reviewers and verification after fixes
