---
name: grill-with-docs
description: Run a grilling session with inline updates to the project's domain glossary and significant architecture decisions. Use when the user asks for this skill or wants decisions documented during the interview.
---

# Grill with docs

Use the `grill-me` interview loop in the main chat. Ask one question with a
recommendation, wait for an answer, then reconsider the next decision. Apply
the following rules during that same interview. Keep any explicit read-only
or documentation limits. In read-only mode, show proposed wording in chat.

## Check the language

Follow the repository's documentation conventions. Check `CONTEXT-MAP.md`
or `GLOSSARY-MAP.md` for the owning context, then read its `CONTEXT.md`
or `GLOSSARY.md`, related ADRs and relevant code. Check the root when there
is no map. If several contexts use the same word differently, resolve which
one the user means before editing.

Surface contradictions with a concrete case. For instance, the glossary may
define cancellation for a whole order while the request describes removing
one line. Propose a precise name and ask which behavior is intended. Separate
what the code does today from what the user wants it to do.

## Record decisions as they settle

- Update the owning glossary when the user settles a domain term. Preserve
  its format. If none exists, create `CONTEXT.md` in the owning context only
  when there is a term to record. Use a short definition under `## Language`
  and list confusing synonyms only if useful. Keep implementation details,
  task notes and general programming vocabulary out of the glossary.
- Offer an architecture decision record only when the decision is costly to
  reverse, would surprise a future reader and involved a genuine trade-off.
  When accepted or already requested, use the local convention or the next
  unused `docs/adr/NNNN-short-title.md`. Record the decision, why it won and
  its main cost. Preserve historical decisions and link superseded records.
- Do not create empty files, duplicate an existing glossary, record guesses
  as decisions or overwrite unrelated edits. If an answer changes, reconcile
  the entries made during this session.

Include changed paths and unresolved terms in the brief. An interview alone
ends here. When the user also requested a change, pass the brief and doc edits
to `orchestrate` for the remaining work and include them in the review scope.
