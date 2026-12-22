# Implementation Plan: Search This Mine

**Branch**: `001-mine-search` | **Spec**: [spec.md](./spec.md)

## Summary
Extend the NoW document search stack into a mine-scoped search over documents and records using the shared Azure AI Search index, a Core API document-collector/orchestration layer, an additional mine-rooted index in the existing PGSync process with an Elasticsearch staging relay for auto-embedded records (research R7b), a usage/cost ledger, mine-scoped permits routes, and a new Core Web tab plus bulk indexing page. Details: [research.md](./research.md), [data-model.md](./data-model.md), [contracts/api.md](./contracts/api.md), [quickstart.md](./quickstart.md).

## Technical Context
- **Languages**: Python (Flask/Core API, FastAPI/Permits, Celery), TypeScript/React (Core Web, common).
- **Storage**: Postgres (Flyway), Azure AI Search, Redis, Document Manager, PGSync (replication slot) for records.
- **AI**: Azure OpenAI (embeddings, answer), Azure Document Intelligence.
- **Testing**: pytest (core-api, permits), Jest (core-web).
- **Constraints**: additive index changes; NoW routes unchanged; feature flag off by default.

## Constitution Check
I Scope isolation: path mine guid + server filter + hit re-check ✔. II Permissions/flags: `requires_role_view_all`, `MINE_SEARCH` flag ✔. III Reuse: extends NoW stack ✔. IV Flyway/additive index ✔. V Tests per story ✔. VI AI safety: prompts, disclaimer, citations ✔. Docs: `docs/search/mine_search.md` ✔. Re-check after R7b/cost design: no violations; the staging index reuses the existing PGSync process.

## Structure
- `services/permits/app/pipelines/document_search/`: `search_index_fields.py`, indexing generalisation, new `mine_search/` (router, pipeline, prompts yaml); `app/tasks/tasks.py` generic task.
- `services/core-api/app/api/mines/search/`: `collectors/` (documents only), `registry.py`, `service.py` (shared permits client base extracted from `NowApplicationSearchService`), `resources/`, `tasks.py`, models, `cli_commands/index_mines.py`.
- `migrations/sql/`: run, rollup, item, usage ledger and cost-rate tables.
- `services/pgsync/schema.json`: additional mine-rooted `mine_search_records` staging index; `services/pgsync-mine-search/`: Elasticsearch staging relay.
- `services/permits/app/pipelines/mine_search/renderers/`: record renderers (one per source type); usage metering.
- `services/common/src/`: `API.ts`, `mineSearchSlice.ts`, `featureFlag.ts`, strings.
- `services/core-web/src/components/search/` (extracted `ScopedAiSearch`, `IndexStatusBadge`), `components/mine/Search/` (see [ui-design.md](./ui-design.md)) and bulk page; `MineNavigation.tsx`, `routes.ts`.
- `docs/search/mine_search.md`.

## Phases
0 research ✔ · 1 design (data model, contracts, quickstart) ✔ · 2 tasks → [tasks.md](./tasks.md).

## Non-document indexing pipeline (research R7b)
Existing PGSync process -> dedicated Elasticsearch staging index -> relay -> permits `/index/records` -> render + embed + upsert/delete. Documents are manual (button, bulk, CLI). Cost: metered units in `mine_document_index_usage`, priced from `mine_search_cost_rate`, admin-only reporting (spec FR-015).

## Permission validation plan
Per source type: tests that deleted/spatial/non-viewable items are excluded at collection (documents) or by PGSync filters/renderers (records, including `deleted_ind` updates); endpoint tests for 401/403 (no role), 403 (flag off), 404 (unknown mine); hit re-check test (foreign `mine_guid` dropped); test that body-supplied `mine_guid` is ignored; permits filter-injection test that caller filters cannot remove the mine filter.

