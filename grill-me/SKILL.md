---
name: grill-me
description: Interview the user about an idea, feature, or fix, one decision at a time. Use for a chat-only grilling session or as the opening of orchestrate.
---

# Grill me

Keep the interview in the main conversation. The user owns the decisions.
You own finding the facts.

1. Check the request, applicable instructions, nearby code, tests and relevant
   docs first. Reuse prior answers. If the repo can answer a question, look it up.
2. Identify the decision that would change the most downstream choices. Start
   there. Ask **one** concrete question, give a recommended answer and explain
   its main consequence. Wait for the reply. A recommendation or silence is
   never an answer. Do not start downstream work while the decision is open.
3. Follow the answer. Drop branches it rules out. Challenge shaky assumptions
   with a real example from the code or a specific counterexample. Ask about
   boundaries, failure behavior, compatibility and proof of success where the
   answers would change the result. Avoid a fixed questionnaire.
4. For a small change, one question can settle the scope. If the request is
   already precise, test its most consequential boundary with an example.
   Stop once the intended behavior, exclusions and observable checks are clear,
   or when the user asks to move on. Respect any explicit approval boundary.

For example, “If two customers share an email, should the export include both?
I recommend keeping both because the billing system identifies customers by ID.”

Summarize the **brief** in a few lines. Include the outcome, in/out of scope,
settled decisions, acceptance examples, assumptions and any open questions.
Preserve the original request's stopping point and permission to edit.

By default keep the brief in chat and make no file changes. When explicitly
paired with `grill-with-docs`, apply its documentation rules as answers arrive.
For an interview alone, stop. For a requested next phase, hand it the brief.
For a requested implementation, continue with `orchestrate` after intake,
without interviewing twice or treating a resolved question as permission to ship.
