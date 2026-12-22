# Analysis: spec ↔ plan ↔ tasks

Re-run after the PGSync staging-relay decision (research R7b), the UI reuse design (ui-design.md) and removal of the intent classifier.

## Coverage

| Requirement | Covered by | Status |
|---|---|---|
| FR-001 tab, FR-012 BETA | T001, T013 | OK |
| FR-002 input, index status, timestamps, re-index, caveat | T013, T018, T013a | OK. Spec text still says "last indexed timestamp"; ui-design.md uses two (records live, documents synced) |
| FR-003 example cards | T027 | OK |
| FR-004/005 two columns, structured answer, counts, citations, disclaimer | T010, T013 | OK (clickable citations in T013) |
| FR-006 states | T013, T018 | OK (never-indexed and indexing-in-progress in T013) |
| FR-008 mine-limited, view-all | T007, T011, T017 | OK |
| FR-009 documents + records coverage | T015, T020–T022, T021 | OK |
| FR-010 selector, mode, cancel | T016–T018 | OK (documents only; records are not user-triggered) |
| FR-011 bulk UI | T028–T031 | OK (documents only) |
| FR-013 NoW unchanged | T003, T006, T009, T013a, T035 | OK. T013a and T012 refactor the NoW UI and slice, so SC-005 now depends on them |
| FR-014 record-level permissions | T007, T011, T020b, T021, T032 | At risk, see finding 1 |
| FR-015 cost tracking, FR-016 limits, SC-007 | T002a, T005a, T016a, T030a, T017/T028 | OK; admin-only gate must be applied in T016a |
| SC-001, 003, 004, 005, 006 | T009, T014, T016, T024, T032, T035 | OK |

Note: FR-007 and SC-002 were removed with the intent classifier; the remaining numbers were not renumbered, so there are gaps by design.

**Constitution check**: no violations. Principle I (scope isolation) by T007/T011; II (permissions/flags) by T001/T017; IV (additive index, Flyway) by T002/T004. The T020 spike confirmed that PGSync 7.0.5 has no supported non-Elasticsearch sink hook; the staging relay is the fallback that preserves its existing incremental behavior.

## Findings and risks

1. **Permissions on the streamed path (FR-014).** Records now bypass the Core API, so permission rules cannot be enforced at ingest. Mitigation: only role gating exists today (research R3), enforced at query time by T007/T011 (mine filter plus hit re-check). Per-source exclusions (soft-deleted rows, restricted parties/contacts) must live in `schema.json` filters or the renderers (T020b/T021). T032 must test each source type.
2. **Soft deletes.** The mine tables use `deleted_ind`, so a "delete" arrives from PGSync as an update, not a row delete. T021/T022 must treat `deleted_ind = true` as removal; add a test (T024).
3. **T020 spike outcome.** PGSync 7.0.5 has no supported sink hook, so the ES-staging relay is selected. T020b/T020c change shape but not the permits endpoint (T022); T020 is complete and gates those tasks.
4. **Rendering lives in permits.** T021 needs code-to-description lookups (permit status, report types), available only in Core API. Decide during T021 whether to bundle lookup data or call Core API; not yet specified in contracts/api.md.
5. **First load and drift.** PGSync bootstrap covers the first load; T021a relay reconciliation and the optional nightly job (T029) cover drift. The `records_as_of` rollup (data-model) must be updated by the relay/permits path, otherwise the UI timestamp is wrong.
6. **Refactor risk to NoW.** T012/T013a change shared code. Existing NoW specs and snapshots must pass unchanged; T013a should land before T013 and is an explicit prerequisite of US1 (dependency line should read US1 needs T010–T014 including T013a).
7. **Cross-mine questions are not handled.** With the redirect removed, such a query just returns whatever the mine's sources support. T010's prompt should instruct the model to answer only from provided sources and say when the sources do not cover the question. This is a prompt requirement, not a feature.
8. **Unconfirmed defaults.** Bulk cooldown (10 min), cap (50 mines per batch) and concurrency (3) are placeholders set in `Config` during T017/T028.
9. **Permit conditions.** Their separate index and CSV/blob indexer stay as they are; T020a reuses the hierarchy helpers on the permits side only.

## Excluded on purpose (no tasks)
Intent classifier and out-of-scope redirect, NRIS inspections, MMS legacy files/OCR, feedback controls, AI Search Scope Principles doc, filters beyond source-type chips, saved searches, cross-mine analysis.

No requirements are uncovered. No orphan tasks. Open items are findings 1 and 4.
