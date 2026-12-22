# Tasks: Search This Mine

Format: `[ID] [P?] [Story] description (path)`. `[P]` = parallelisable. Stories: US1 search tab, US2 index from tab, US3 records, US4 empty state, US5 bulk.

## Phase 1: Setup
- [X] T001 Add `MINE_SEARCH` flag in `core-api/app/api/utils/feature_flag.py` and `common/src/utils/featureFlag.ts`; document in `docs/feature_flags.md`
- [X] T002 Migration: `mine_document_index_run`, `mine_document_index_source`, `mine_document_index_item` (`migrations/sql/`)
- [X] T002a Migration: `mine_search_cost_rate` and `mine_document_index_usage` ledger (rate seeding deferred)
- [X] T003 [P] Extract shared permits OAuth client base from `now_application_search_service.py` (NoW public API unchanged)

## Phase 2: Foundation (blocks all stories)
- [X] T004 Add index fields `source_type, source_guid, source_label, record_id, as_of, content_hash`; make `now_application_guid` optional (`permits/.../search_index_fields.py`, `create_search_index.py`)
- [X] T005 Pass new metadata through chunk builder/indexing; new deterministic chunk IDs (`artifact_chunk_builder.py`, `indexing.py`)
- [X] T005a Meter usage in permits: Document Intelligence page count per document, Azure OpenAI embedding `usage.total_tokens` per batch attributed to items, answer-time LLM tokens; return per-item `usage` in status/poll payloads
- [X] T006 Generic scope-aware `run_document_indexing` task + Redis keys; NoW task delegates (`permits/app/tasks/tasks.py`, `document_search_resource.py`)
- [X] T007 Permits `mine_search` router: search, index, status, cancel, prune; mount in `app.py`; mandatory mine filter + hit re-check
- [X] T008 Core API models for run/rollup/item (`core-api/app/api/mines/search/models/`)
- [X] T009 [P] Tests: index fields, filter injection (caller cannot override mine filter), NoW regression (permits)

## Phase 3: US1 Search tab (P1)
- [X] T010 Mine answer pipeline + `mine_search_prompts.yaml` (structured sections, source counts, citations, disclaimer, diversification)
- [X] T011 Core API `MineSearchService.search` + `POST /mines/{guid}/search` SSE with artifact URL enrichment, hit mine re-check
- [X] T012 [P] Common: API constants; `createScopedSearchSlice` factory extracted from `nowApplicationSearchSlice` (NoW slice rebuilt on it, public selectors/thunks unchanged); `mineSearchSlice.ts`
- [X] T013a Extract `components/search/ScopedAiSearch.tsx`, `IndexStatusBadge`, `LastIndexedLabel` from `NowApplicationDocumentSearch.tsx`; NoW component becomes a wrapper; existing NoW specs/snapshots pass unchanged (ui-design.md)
- [X] T013 [P] Core Web: tab in `MineNavigation.tsx` (BETA tag), route, `MineSearch.tsx` wrapper over ScopedAiSearch, `MineSourceResultItem`, source-type chips, clickable citations + source counts + disclaimer in answer panel, URL `?q=`, aria-live states: loading/no-results/error/indexing-in-progress/never-indexed
- [X] T014 Tests: core-api search resource (401/403/404/flag), Jest for states and nav, snapshot updates

## Phase 4: US2 Index from tab (P1)
- [X] T015 File collectors + registry: now_application, permit/amendment/package, report, incident, explosives, notice_of_departure, project, generic mine_document; skip deleted/spatial
- [X] T016 `MineSearchService` index/status/cancel/prune; orchestration Celery task (bounded concurrency, poll, stale guard, changed-only via item hashes, rollup update)
- [ ] T016a Core API persists usage rows with the rate snapshot (`cost_usd`); cost endpoints `GET .../index/cost` (mine) and admin range/CSV; dry-run estimate for bulk (T028); tests: costing math, skipped items cost 0, retries not double-counted (idempotent on run_id+item_key+meter)
- [X] T017 Resources: `GET sources`, `POST index`, `GET status`, `DELETE index` with cooldown/caps
- [X] T018 [P] Core Web: `MineIndexPanel` (two timestamps, status, progress, cancel, per-source counts) and source selector modal (counts, last indexed, changed/full mode)
- [X] T019 Tests: collectors per type (exclusions), run lifecycle (cancel/stale), selector Jest

## Phase 5: US3 Records (P2)
- [X] T020 SPIKE (do first): confirm PGSync 7.0.5 extension point for a custom sink; outcome recorded in research.md R7b (no supported sink hook; use an ES staging index and relay)
- [X] T020b Extend existing PGSync config (`services/pgsync/schema.json`) with `mine_search_records`, a mine-rooted staging index and index-derived replication slot/checkpoint namespace; include mine summary, permit > amendments > conditions, required reports (+submissions/status), party appointments/contacts, and global-search types (party, NoD, explosives permit, NoW). Reuse the current PGSync image and deployment; keep existing global-search indices unchanged. Deployment bootstraps all configured indices and causes a full resync (accepted)
- [X] T020c ES staging relay (`services/pgsync-mine-search/relay.py`): reads `mine_search_records`, flattens mine-rooted source records and POSTs raw batches (<=50) to permits `index/records` with mine path, `source_type`, `record_id`, and raw record/context; persists key inventory and reconciles missing staging keys as deletes; retries/backoff and dead-letter log
- [X] T020a Permit condition rendering (`permits/app/pipelines/mine_search/renderers/permit_condition.py`): mirror the export's hierarchy and parent-merge rules for the shared index renderer; the records endpoint owns shared-index writes (never the separate condition index/indexer)
- [X] T021 Permits-side renderers (`permits/app/pipelines/mine_search/renderers/`), one per `source_type`, turning PGSync documents into deterministic text (code->description lookups, as_of). Include global-search types
- [X] T021a Reconcile/backfill: PGSync bootstrap for first load plus per-mine relay reconciliation (hash diff staging keys vs `mine_document_index_item`) for the manual button and drift repair
- [X] T022 Permits `POST /mine_search/{mine_guid}/index/records` (service-authenticated from sink): token-aware split, batched embeddings (always on), hash skip, deterministic-ID upsert; delete handling by `record_id`; update rollup `records_as_of`
- [X] T023 [P] Core Web `RecordResultItem` (type icon, label, snippet); `mineSearchLinks.ts` maps `source_type`+`source_guid`(+`mine_guid`) to Core routes, unit-tested per type
- [X] T024 Tests: renderers deterministic, unchanged hash skipped, delete event removes chunks, batch limit, sink retry, deep links, mine filter cannot be overridden

## Phase 6: US4 Empty state (P2)
- [X] T027 [P] `MineSearchSplashScreen`: example cards grouped by mine record area, reusing the NoW splash structure; click runs query; Jest

## Phase 7: US5 Bulk (P3)
- [X] T028 Bulk endpoint with dry-run, filters, caps, low-priority queue; runs list, cancel, retry, mine-picker endpoints (dry-run cost estimate explicitly unavailable until rates are configured)
- [X] T029 `flask index-mines` CLI (`cli_commands/index_mines.py`) for documents; optional nightly records reconcile job as a drift safety net (flag, off by default)
- [X] T030 [P] Core Web bulk page: mine multi-select with quick filters, source checklist, dry-run, runs table, cancel/retry
- [ ] T030a Core Web: cost columns in runs table and per-mine panel (total, per document drill-down), dry-run estimate display
- [X] T031 Tests: bulk permissions, caps, dry-run, retry; Jest for bulk page (Core API pytest blocked by missing `flask_cors`)

## Phase 8: Polish
- [X] T032 Permission test matrix per source type (FR-014/SC-006)
- [X] T033a Structured search/index lifecycle logs, per-user search rate limit, and trimmed query length limit
- [ ] T033b Metrics export (the current OpenTelemetry collector pipeline has no metrics exporter)
- [X] T034 Docs `docs/search/mine_search.md`, update `now_document_search.md` index fields, architecture diagram
- [ ] T035 Run full pytest (permits, core-api) and Jest; confirm NoW tests pass

## Dependencies
T001-T003 → T004-T009 → all stories (T020 spike gates T020b/c). US1 needs T010-T014 (incl. T013a). US2 needs T015-T019 (needs T008). US3 needs T020-T024 (needs T015/T016 orchestration).  US4 needs T013. US5 needs T016/T017. Polish last.
