# Data Model: Search This Mine

## Azure AI Search index (shared, additive)
New fields on existing NoW document index (`search_index_fields.py`):
| Field | Type | Notes |
|---|---|---|
| `source_type` | String | filterable, facetable. now_application, permit, permit_amendment, permit_condition, required_report, report_submission, incident, explosives_permit, notice_of_departure, project, mine_document, contact, party, mine, mine_summary |
| `source_guid` | String | filterable. owning record id |
| `source_label` | String | searchable. e.g. permit number, report name |
| `record_id` | String | filterable. set for record chunks (no file) |
| `as_of` | DateTimeOffset | retrievable |
| `content_hash` | String | retrievable. change detection for records |
`now_application_guid` becomes optional (null for non-NoW chunks). `mine_guid` stays filterable and is the mandatory filter for mine routes. `artifact_type='record'` marks record chunks. Chunk ID: sha256(mine_guid + source_type + (document_manager_guid|record_id) + chunk_idx).

## Postgres (Flyway)
### `mine_document_index_run`
`mine_document_index_run_id` uuid PK; `mine_guid` uuid FK mine NOT NULL; `status` (running|success|partial|error|cancelled); `source_types` text[]; `mode` (changed|full); `trigger_type` (manual|bulk|scheduled); `document_count`, `record_count`, `items_processed`, `error_count` int; `error_message`; `last_run_start` NOT NULL, `last_run_end`; `core_status_task_id`; `bulk_batch_id` uuid null; audit columns (`create_user`, `create_timestamp`, `update_user`, `update_timestamp`).
Index on (`mine_guid`, `create_timestamp` desc), (`bulk_batch_id`).

### `mine_document_index_source` (rollup)
PK (`mine_guid`, `source_type`); `last_indexed` timestamp (documents); `records_as_of` timestamp (records, set by the relay/permits); `indexed_count` int; `last_run_id` FK. Updated when a run finishes. Drives selector "last indexed" and counts.

### `mine_document_index_item` (change detection)
PK (`mine_guid`, `source_type`, `item_key`); `content_hash`; `indexed_at`; `chunk_count`. `item_key` = `{source_type}:record:{record_id}` for records or `{source_type}:{document_manager_guid}` for files. The `record:` discriminator keeps record reconciliation from pruning file-document entries that share a `source_type`. Used for changed-only diff and prune (keys present here but absent from the current collection are pruned).

## Core API transient types
- `ManifestItem`: document_manager_guid, document_name, document_type, mine_guid, source_type, source_guid, source_label, submitted_date.
- `RecordItem`: record_id, source_type, source_guid, source_label, text, as_of, content_hash. No stored link: Core Web builds the deep link from `mine_guid` + `source_type` + `source_guid` (route map in `mineSearchLinks.ts`), so route changes never need a reindex.
- Collector registry: source_type → file collector (`count`, `collect`). Records are not collected by Core API: an additional mine-rooted index in the existing PGSync process writes to Elasticsearch staging and a relay sends raw `StagedRecordItem`s (research R7b); permits-side renderers turn these into `RecordItem`s.
- Rollup adds `records_as_of` (timestamp of last record upsert); `last_indexed` applies to documents.

## State transitions (run)
running → success | error | cancelled; running → error on stale timeout (90 min, same as NoW).

## Cost tracking (usage ledger)
Record metered **units**, not dollars; price them with a rate table so rate changes never rewrite history.
- `mine_document_index_usage` (append-only): `usage_id` PK, nullable `run_id` FK (queries are not index runs), `mine_guid`, `source_type`, nullable `item_key` (same key as `mine_document_index_item`; document_manager_guid or record_id), `meter` (`di_pages` | `embedding_tokens` | `llm_input_tokens` | `llm_output_tokens`), `model`, `quantity`, `unit_price_usd` (snapshot at write time), `cost_usd` (quantity x price), `phase` (`index` | `query`), `user_id`, `recorded_at`. Unchanged/skipped items write no rows (cost 0). Query usage is keyed to the mine and user.
- `mine_search_cost_rate`: `meter`, `model`, `unit_price_usd`, `effective_from`; seeded by migration, edited by admins/config. Ledger snapshots the rate used.
- Rollups are queries (`SUM(cost_usd)` grouped by run, mine, item, source_type), not stored.
- Not attributable per item: the fixed Azure AI Search tier cost. Reported separately as overhead and excluded from per-mine figures.
