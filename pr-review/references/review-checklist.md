# Review checklist

Prompts to think with, not boxes to tick. Skip lenses that clearly don't apply
to the change (a CSS tweak has no transaction boundaries). Each section lists
what to look for and the kind of evidence that turns a hunch into a finding.

## Contents
1. Correctness
2. Production failure scenarios
3. Security
4. Data consistency
5. Concurrency
6. Backwards compatibility
7. Architecture
8. Meaningful missing tests
9. Design & maintainability (SOLID, DRY, clean code, readability)
10. Modern practices by stack

---

## 1. Correctness

- Does the code actually implement what the PR/issue describes? Any requirement
  missed or implemented differently?
- Boundaries: empty collections, null/undefined/optional, zero, negative,
  max values, off-by-one, inclusive vs exclusive ranges, pagination edges.
- Time: time zones, DST, `LocalDate` vs `Instant`, end-of-month, leap years,
  clock skew, comparing dates as strings.
- Money/numbers: floating point for currency, rounding mode, integer overflow,
  unit mismatches (ms vs s, øre vs kroner, percent vs fraction).
- Strings: locale-sensitive casing/formatting, encoding, trimming, equality vs
  identity.
- Control flow: inverted conditions, missing `else`, early returns that skip
  cleanup, fall-through, swallowed exceptions, wrong operator precedence.
- Error handling: are errors surfaced, mapped to the right status/type, and
  logged once? Is a failure silently turned into a default/empty value?
- State: is mutable state reset correctly? Are caches invalidated when the
  underlying data changes?
- Copy-paste errors: duplicated blocks where one variable wasn't renamed.

## 2. Production failure scenarios

Ask "what happens when…" for each external interaction the change adds or
modifies:

- …the downstream is slow? Timeouts set (connect *and* read)? Reasonable
  values? Does a slow dependency exhaust threads/connections?
- …it fails or returns garbage? Retries with backoff and a cap? Retrying only
  idempotent operations? Circuit breaker / fallback where the repo uses them?
- …it partially succeeds? (Step 2 of 3 fails — what state are we left in?)
- …input is huge, malformed, or malicious? Unbounded lists, missing size
  limits, N+1 queries, loading whole tables into memory, missing pagination.
- …config/secret/feature flag is missing or wrong in an environment? Fail fast
  at startup vs. fail on first request.
- …we deploy? Rolling deploy with old and new versions side by side, DB
  migration ordering relative to code, readiness/liveness probe impact,
  startup time.
- …we need to roll back? Is the change (especially migrations or message
  formats) reversible?
- Observability: can on-call tell this broke? Meaningful logs (with
  correlation ids, without PII/secrets), metrics, traces on new paths; log
  levels sensible (no ERROR for expected cases, no logs in tight loops).
- Resource leaks: unclosed streams/clients/connections, listeners never
  removed, unbounded caches/queues, goroutines/coroutines/tasks never
  cancelled.

## 3. Security

- **Authorization**: every new endpoint/handler/query checks the caller may
  access *this* resource (not just "is logged in"). Watch for IDOR — IDs from
  the request used without ownership checks.
- **Authentication**: new routes accidentally public? Auth config changes,
  token validation (issuer, audience, expiry, signature).
- **Injection**: SQL/NoSQL built by string concatenation, shell commands,
  LDAP, XPath, template injection, log injection, path traversal from user
  input, unsafe deserialization.
- **Web**: XSS (`dangerouslySetInnerHTML`, `v-html`, unescaped templates),
  CSRF on state-changing cookie-auth endpoints, open redirects, CORS `*` with
  credentials, missing security headers where the repo sets them.
- **Secrets**: credentials, tokens, connection strings in code, config, tests,
  logs, error messages or front-end bundles.
- **Sensitive data**: PII/health/financial data logged, returned in excess
  fields, cached, or sent to third parties; retention/deletion obligations
  (GDPR).
- **SSRF**: server fetches a URL influenced by user input.
- **Dependencies**: new libraries — maintained, reputable, license OK,
  pinned; known-vulnerable versions.
- **Crypto**: home-grown crypto, weak algorithms, static IVs, `Random` instead
  of a CSPRNG for tokens.

## 4. Data consistency

- Transaction boundaries: are related writes atomic? Is a remote call or
  message publish inside a DB transaction (holding locks, or publishing
  something that later rolls back)?
- Dual writes (DB + queue/cache/other service) without outbox or compensation.
- Idempotency: can retries, at-least-once delivery, double clicks or replays
  create duplicates or double-apply effects? Idempotency keys / unique
  constraints?
- Invariants enforced in the DB (constraints, unique indexes, FKs, NOT NULL)
  vs only in application code.
- Migrations: backward-compatible with the currently running code
  (expand → migrate → contract)? Locking a big table? Default values on large
  tables? Data backfill correctness and re-runnability? Down/rollback path?
- Read-your-writes and replication lag; stale caches after writes.
- Event ordering assumptions; consumers handling out-of-order or duplicate
  events.
- Soft-delete / multi-tenancy filters applied consistently in new queries.

## 5. Concurrency

- Shared mutable state in singletons/beans/services/module scope (e.g. a field
  in a Spring `@Service`, a module-level variable in Node).
- Check-then-act races (read → decide → write without a lock or conditional
  update / optimistic locking).
- Lost updates: missing version column / ETag / `SELECT … FOR UPDATE` where
  concurrent edits are plausible.
- Non-thread-safe types used concurrently (`HashMap`, `SimpleDateFormat`,
  `List` in parallel streams).
- Async misuse: un-awaited promises, `async void`, fire-and-forget without
  error handling, blocking calls on event loops / coroutine dispatchers,
  `.Result`/`.Wait()` deadlocks, `runBlocking` in request paths.
- Coroutine/task scope and cancellation propagated correctly; structured
  concurrency respected.
- Scheduled jobs running on multiple replicas at once (need a lock/leader?).
- Deadlocks from inconsistent lock ordering; holding locks across I/O.
- React: stale closures, effects without cleanup, race between overlapping
  fetches (out-of-order responses overwriting newer state).

## 6. Backwards compatibility

- Public/REST/GraphQL API: removed or renamed fields, changed types,
  nullability, enum values added (do clients handle unknown values?),
  changed status codes or error shapes, changed defaults, pagination changes.
- Events/messages: schema changes readable by old consumers and by new
  consumers reading old messages still in the queue/topic.
- DB schema used by other services or by the previous app version during a
  rolling deploy.
- Config/env vars/feature flags renamed or removed without a fallback.
- Shared libraries: breaking signature changes, semver bump needed.
- Persisted data (JSON blobs, caches, cookies, local storage) written by the
  old version still readable by the new version.
- If breaking is intentional: versioned, documented, consumers identified,
  migration path described?

## 7. Architecture

- Does the change follow the repo's layering (e.g. controller → service →
  repository; domain not depending on infrastructure; UI components not
  calling APIs directly if the repo uses hooks/services)?
- Is business logic in the right place, or leaking into controllers, mappers,
  SQL, UI components, or config?
- New coupling: modules reaching into each other's internals, circular
  dependencies, a new dependency on another team's service/DB.
- Is a new abstraction/pattern introduced where an existing one already
  solves this? Conversely, is the change fighting the existing design and
  should it extend it instead?
- Right granularity: a God class/service growing further; a feature split
  across too many tiny indirections.
- Configuration vs code: hard-coded URLs, environment-specific values,
  magic numbers that belong in config.
- Cross-cutting concerns (auth, logging, error handling, validation) handled
  the way the rest of the repo does.

## 8. Meaningful missing tests

Test what the application owns: domain and application decisions,
validation, mapping, persistence, authorization and observable API results.
Ask for tests that would fail if the new behaviour broke.

Worth flagging:
- New branches of business logic with no test hitting them.
- The bug a fix addresses has no regression test reproducing it.
- Error/edge paths identified in sections 1–6 (timeouts, invalid input,
  concurrent update, unauthorized access) without tests.
- Authorization rules on new endpoints (a test that the *wrong* user is
  denied).
- Migrations / persistence mappings for new columns/entities.
- Contract changes without contract/API tests where the repo has them.
- Tests that exist but don't assert the important thing (only "no exception",
  over-mocked so the real logic never runs, snapshot that accepts anything).

Not worth flagging:
- Tests proving DI wiring resolves, config values bind, endpoint metadata is
  declared, or the framework behaves as documented.
- Trivial getters/setters, constants, re-exports, type hierarchies.
- Chasing a coverage percentage.

Suggest *what scenario* to test and roughly where (existing test file / level:
unit, integration, e2e), matching the repo's existing test style.

## 9. Design & maintainability

**SOLID** — flag when it causes real pain, not as dogma:
- *Single responsibility*: a class/function now doing several unrelated things
  (e.g. fetching, transforming, persisting and notifying).
- *Open/closed*: adding a case requires editing a growing `when`/`switch`
  scattered across files instead of one place.
- *Liskov*: subtype that throws `UnsupportedOperation` or weakens guarantees.
- *Interface segregation*: consumers forced to depend on large interfaces
  they barely use.
- *Dependency inversion*: domain/service code constructing infrastructure
  directly, making it untestable or tightly coupled.

**DRY** — duplicated *knowledge* (business rules, validation, mappings,
constants) is the problem; similar-looking code that may diverge is fine.
Prefer flagging duplication of rules over duplication of syntax. Don't
recommend a premature abstraction for two call sites.

**Clean code & readability**:
- Names that reveal intent; no misleading names after the change.
- Functions doing one thing at one level of abstraction; deep nesting
  replaceable by guard clauses.
- Boolean flag parameters, long parameter lists, primitive obsession where a
  small type would prevent bugs.
- Dead code, commented-out code, leftover debug logging, TODOs without a
  ticket.
- Comments explaining *why* where non-obvious; no comments restating code.
- Consistency with surrounding code.
- Over-engineering: generic frameworks, extra layers or configurability with
  a single use.

## 10. Modern practices by stack

Use the language/framework *versions actually in the repo* (check build
files) — don't suggest features the project can't use.

- **Kotlin**: null-safety instead of `!!`; `val` over `var`; data/value/sealed
  classes for modeling; `when` exhaustiveness over sealed types; scope
  functions used for clarity not cleverness; structured concurrency with
  coroutines; `kotlinx.serialization`/Jackson Kotlin module configured for
  nullability.
- **Java**: records, sealed interfaces, pattern matching, `Optional` as return
  type (not field/param), `java.time`, try-with-resources, virtual threads if
  on 21+ and the repo uses them.
- **Spring Boot**: constructor injection; `@Transactional` on public methods
  invoked through the proxy (not self-invocation); `@ConfigurationProperties`
  with validation over scattered `@Value`; `RestClient`/`WebClient` with
  timeouts; Problem Details for errors if the repo uses them.
- **TypeScript**: strict typing, no `any` leaks, discriminated unions,
  exhaustive `switch` with `never`, `unknown` + narrowing for external data,
  runtime validation (e.g. zod) at trust boundaries.
- **React**: hooks rules; derived state computed, not synced via effects;
  effect cleanup and dependency arrays correct; keys stable; server/client
  component boundaries (Next.js) respected; data fetching via the repo's
  chosen library (React Query/SWR/etc.); accessibility (labels, roles,
  keyboard).
- **C# / .NET**: nullable reference types respected; `async` all the way with
  `CancellationToken` passed through; `IHttpClientFactory`/typed clients;
  `IOptions<T>` with validation; records for DTOs; no sync-over-async.
- **SQL / migrations**: parameterized queries, indexes for new query
  patterns, online-safe DDL for large tables.
- **Infra / CI / K8s**: resource requests/limits, probes, secrets from the
  secret store, least-privilege identities, pinned action versions.
