# Claude Code agents

The six [agents](agents/) cover the same phases as the Codex roles, using
Claude Code's own controls. Each one preloads its phase skill, sets a model
and effort, and has its tools limited to the job.

| Agent | Skill | Model | Effort | Tools |
|---|---|---|---|---|
| investigator | `investigate` | sonnet | high | Read, search, Bash, web |
| designer | `design` | opus | high | Read, search, Bash, web |
| planner | `plan` | opus | high | Read, search, Bash |
| implementer | `implement` | opus | medium | All except spawning agents |
| reviewer | `pr-review` | opus | high | Read, search, Bash |
| high-risk-reviewer | `pr-review` | opus | xhigh | Read, search, Bash |

No agent can spawn another. The five read-only agents have no file editing
tools. They keep Bash for Git and test commands, so for shell commands the
read-only rule is an instruction and your permission settings still matter.

## Install

Preview, then apply from the repository root.

```sh
python3 scripts/link.py --client claude
python3 scripts/link.py --client claude --apply
```

The skills are linked in `~/.claude/skills/` and the agents are copied to
`~/.claude/agents/`. Set `CLAUDE_CONFIG_DIR` to use another directory. Start a
fresh session afterwards.

- **Install the phase skills with the agents.** Claude Code skips a missing
  preloaded skill and only notes it in the debug log.
- **Existing skills with the same name are conflicts.** Add
  `--skip-skill <name>` to keep yours, or move it away to use this version.
- **Some names replace Claude Code's own commands.** The `plan` skill takes over
  `/plan` in local terminal sessions. Use Shift+Tab for the built-in plan mode.
  The `design` skill likewise replaces the bundled `/design`.

Claude Code reads a project's `AGENTS.md` only when there is no `CLAUDE.md` or
`CLAUDE.local.md` in that directory or above it. Where one exists, add
`@AGENTS.md` to it to load the [routing rules](../AGENTS.md.example).

## Tune the models

Edit `model` and `effort` in the installed copy. `model` takes an alias such as
`sonnet`, a full model ID, or `inherit` for the session's model. The installer
reports an edited copy as a conflict on the next run, so move it away before
upgrading and reapply your changes.

If you configure a fallback model chain, Claude Code can move an agent to
another model when its own is unavailable. Leave the chain unset if you want the
workflow's rule against substituting models to hold.

See the Claude Code docs on [subagents](https://code.claude.com/docs/en/sub-agents)
and [skills](https://code.claude.com/docs/en/skills).
