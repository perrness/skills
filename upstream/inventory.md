# Initial upstream review

The [manifest](manifest.json) records two initial snapshots. The discovery
baseline covers all skill directories under each source root. The reviewed
revision records the starting point for each tracked mapping after comparing it
with the shipped skill's contract. These decisions adopt no new upstream
changes. Each later mapping advance records its own review.

| Upstream inputs | Local decision |
|---|---|
| Matt's `grill-me` and `grilling` | Adapt in `grill-me`. Keep one question at a time, explicit stopping and the main chat's decision ownership. |
| Matt's `grill-with-docs`, `grilling` and `domain-modeling` | Adapt in `grill-with-docs`. Keep the same interview and update scoped glossary and ADR files only with the documented permission. |
| Matt's `improve-codebase-architecture` and `codebase-design` | Adapt in `architecture-review`. Keep evidence from actual callers and tests, a bounded recommendation and explicit selection before implementation. |
| Matt's `tdd` | Watch for improvements to behavior-first regression checks. Keep the existing `implement` and `verify` responsibilities. |
| Lauren's `correct` | Adapt in `correct`. Keep a read-only proposal and require selection before changing behavior. |
| Lauren's `create-verification-skill` | Adapt in `create-verification`. Keep the reviewed feature map, preview first and preserve evidence outside the generated skill. |
| Lauren's `maintain-verification-skill` | Adapt in `maintain-verification`. Keep source checks as the default and require permission for live runs and changes. |
| Lauren's `no-prose` | Adapt in `simplify-instructions`. Keep evidence and local exceptions, with an approved override path for personal edits. |
| Lauren's `statechart` | Watch for formal verification use cases. Keep existing verification skills focused on available project checks. |

Other local skills keep their current workflows in personal mode even where
an upstream catalog covers related responsibilities. No skill is currently
tracked as an unchanged copy. The upstream skills below are inventoried for
discovery only unless the table gives them a mapping. Other plugin roots in
`cursor/plugins` fall outside this inventory.

Preserve the original MIT notices for reused material. See the notices from
[Matt Pocock](licenses/matt-MIT.txt) and [Lauren Tan](licenses/pstack-MIT.txt).

## matt catalog (39 skills)

Snapshot [`6634aff3416b6cd9cc6ac825ab68349096ff35eb`](https://github.com/mattpocock/skills/tree/6634aff3416b6cd9cc6ac825ab68349096ff35eb/skills).

- `skills/engineering/ask-matt`
- `skills/engineering/code-review`
- `skills/engineering/codebase-design`
- `skills/engineering/diagnosing-bugs`
- `skills/engineering/domain-modeling`
- `skills/engineering/grill-with-docs`
- `skills/engineering/implement-spec`
- `skills/engineering/implement`
- `skills/engineering/improve-codebase-architecture`
- `skills/engineering/pr`
- `skills/engineering/prototype`
- `skills/engineering/research`
- `skills/engineering/retro`
- `skills/engineering/setup-matt-pocock-skills`
- `skills/engineering/tdd`
- `skills/engineering/to-spec`
- `skills/engineering/to-tickets`
- `skills/engineering/triage`
- `skills/engineering/wayfinder`
- `skills/engineering/wizard`
- `skills/in-progress/claude-handoff`
- `skills/in-progress/ea`
- `skills/in-progress/loop-me`
- `skills/in-progress/perfect-docs`
- `skills/in-progress/setup-ts-deep-modules`
- `skills/in-progress/software-factory`
- `skills/in-progress/writing-beats`
- `skills/in-progress/writing-fragments`
- `skills/in-progress/writing-shape`
- `skills/misc/git-guardrails-claude-code`
- `skills/misc/migrate-to-shoehorn`
- `skills/misc/scaffold-exercises`
- `skills/productivity/grill-me`
- `skills/productivity/grilling`
- `skills/productivity/handoff`
- `skills/productivity/teach`
- `skills/productivity/to-questionnaire`
- `skills/productivity/wait-what`
- `skills/productivity/writing-for-agents`

## pstack catalog (63 skills)

Snapshot [`6e5454d3122958dd6a90e7299668a37cf2440ec3`](https://github.com/cursor/plugins/tree/6e5454d3122958dd6a90e7299668a37cf2440ec3/pstack).

- `pstack/automations/benny/skills/reproduce-and-fix-issues`
- `pstack/automations/benny/skills/setup-benny`
- `pstack/automations/benny/skills/triage-issue-reports`
- `pstack/skills/architect`
- `pstack/skills/arena`
- `pstack/skills/automate-me`
- `pstack/skills/benchmark-checklist`
- `pstack/skills/blast-radius`
- `pstack/skills/bro`
- `pstack/skills/correct`
- `pstack/skills/create-formal-verification-skill`
- `pstack/skills/create-verification-skill`
- `pstack/skills/figure-it-out`
- `pstack/skills/how`
- `pstack/skills/in-your-own-words`
- `pstack/skills/interrogate`
- `pstack/skills/ketchup-video`
- `pstack/skills/ketchup`
- `pstack/skills/maintain-formal-verification-skill`
- `pstack/skills/maintain-verification-skill`
- `pstack/skills/make-bot-ui`
- `pstack/skills/no-comments`
- `pstack/skills/no-prose`
- `pstack/skills/poteto-help`
- `pstack/skills/poteto-mode`
- `pstack/skills/principle-attack-the-premise`
- `pstack/skills/principle-boundary-discipline`
- `pstack/skills/principle-build-the-lever`
- `pstack/skills/principle-encode-lessons-in-structure`
- `pstack/skills/principle-exhaust-the-design-space`
- `pstack/skills/principle-experience-first`
- `pstack/skills/principle-explain-the-number`
- `pstack/skills/principle-fix-root-causes`
- `pstack/skills/principle-foundational-thinking`
- `pstack/skills/principle-guard-the-context-window`
- `pstack/skills/principle-laziness-protocol`
- `pstack/skills/principle-make-operations-idempotent`
- `pstack/skills/principle-migrate-callers-then-delete-legacy-apis`
- `pstack/skills/principle-minimize-reader-load`
- `pstack/skills/principle-model-the-domain`
- `pstack/skills/principle-never-block-on-the-human`
- `pstack/skills/principle-outcome-oriented-execution`
- `pstack/skills/principle-prove-it-works`
- `pstack/skills/principle-redesign-from-first-principles`
- `pstack/skills/principle-separate-before-serializing-shared-state`
- `pstack/skills/principle-sequence-verifiable-units`
- `pstack/skills/principle-subtract-before-you-add`
- `pstack/skills/principle-test-behavior-not-implementation`
- `pstack/skills/principle-type-system-discipline`
- `pstack/skills/recall`
- `pstack/skills/reflect`
- `pstack/skills/reframe`
- `pstack/skills/setup-pstack`
- `pstack/skills/sharpen`
- `pstack/skills/show-me-your-work`
- `pstack/skills/statechart`
- `pstack/skills/swarm`
- `pstack/skills/tdd`
- `pstack/skills/teach`
- `pstack/skills/technical-writing`
- `pstack/skills/typescript-best-practices`
- `pstack/skills/unslop`
- `pstack/skills/why`
