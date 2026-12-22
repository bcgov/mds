# Contracts: Search This Mine

All Core API endpoints require `core_view_all` (`requires_role_view_all`) and feature flag `MINE_SEARCH` (403 when off). `mine_guid` always comes from the path; unknown mine → 404.

## Core API (`/mines/...`)
| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/mines/{mine_guid}/search/sources` | – | `[{source_type, label, kind: document\|record, count, last_indexed (documents), records_as_of (records), status}]` |
| POST | `/mines/{mine_guid}/search` | `{query: string (1..500)}` | `text/event-stream` (see events) |
| POST | `/mines/{mine_guid}/search/index` | `{source_types?: string[], mode: 'changed'\|'full'}` | `202 {run_id, status:'running'}`; 409 if already running |
| GET | `/mines/{mine_guid}/search/index/status` | – | `{status, last_run_start, last_run_end, items_processed, error_count, document_count, record_count, error_message}` |
| DELETE | `/mines/{mine_guid}/search/index` | – | `{status:'cancelled'}` |
| POST | `/mines/search/index/bulk` | `{mine_guids?: uuid[], filters?: {region?, major_mine_ind?, has_permits?}, source_types?: string[], mode?: 'changed'\|'full', dry_run: bool}` | At most 50 mines; default mode is `changed` and default sources are all registered document sources. Dry run: `{mines:[{mine_guid, doc_count, record_count}], totals, cost_estimate:{available:false, reason}}`; otherwise `202 {bulk_batch_id, run_ids[], skipped[]}`. Limit exceeded → 422. |
| GET | `/mines/search/index/runs` | query: `bulk_batch_id?, status?, page?, per_page?` | paginated runs; `per_page` max 100 |
| DELETE | `/mines/search/index/runs/{run_id}` | – | cancel one active run |
| POST | `/mines/search/index/runs/{run_id}/retry` | – | `202` new run for latest failed bulk run |
| GET | `/mines/search/index/mine-picker` | query: `q?, region?, major_mine_ind?, has_permits?, page?, per_page?` | paginated mines for bulk selector; `per_page` max 100 |

## SSE events (`POST /mines/{mine_guid}/search`)
- `documents`: `{documents: [{content, score, meta:{source_type, source_guid, source_label, document_name, document_manager_guid?, record_id?, page?, artifact_presigned_url?, mine_guid}}], facets?}`
- `ai_start`: `{}`
- `prompt`: `{answer_markdown, source_counts: {source_type: n}, citations: [{n, source_guid, ...}]}`
- `ai_complete`: `{}`
- `error`: `{message}`
Hits whose `meta.mine_guid` != path guid are dropped before emission.

## Permits service (OAuth client credentials, via Core API only)
| Method | Path | Notes |
|---|---|---|
| POST | `/mine_search/{mine_guid}/search` | body `{query}`; injects `mine_guid` filter |
| POST | `/mine_search/{mine_guid}/index` | multipart single file + metadata array (as NoW); 409 if doc task running |
| POST | `/mine_search/{mine_guid}/index/records` | OAuth service-client JSON `{items: [StagedRecordItem]}` max 50 per call; validates each body's `mine_guid` against the path, renders raw data, skips unchanged hashes, token-splits and enqueues embedding/upsert (no OCR); 409 if same item key is running |
| GET | `/mine_search/{mine_guid}/index/records/{task_id}` | Relay-only task status; the task must still be associated with the path mine. The relay commits inventory hashes only after task success. |
| GET | `/mine_search/{mine_guid}/index/status` | aggregate over Celery tasks |
| DELETE | `/mine_search/{mine_guid}/index` | cancel |
| POST | `/mine_search/{mine_guid}/index/prune` | body `{remove_keys: [item_key]}`; deletes chunks for those keys (mine-scoped) |
Existing `/document_search/{now_application_guid}/...` routes are unchanged.

`StagedRecordItem = {mine_guid, item_key, record_id, source_type, source_guid, content_hash, as_of, record, context}`. Record keys use `{source_type}:record:{record_id}` to avoid collisions with file-document inventory keys. The relay sends raw PGSync source objects and parent context; permit-condition context additionally includes that condition's ancestor chain. Permits-side renderers convert these to rendered `RecordItem`s before indexing. Records are split at token boundaries before embedding; unchanged hashes are skipped and delete/prune operations filter by the path mine, source type, and record id.

Permits dispatches a deterministic renderer for each staged `source_type`. When PGSync supplies a joined `description`, renderers use it in place of its code; codes without a joined description remain visible as codes. Only permit-condition rendering interprets condition hierarchy; other types use their record fields and ordinary parent context.

Note: `index/records` is called by the PGSync staging relay (OAuth client credentials), not by Core Web. The endpoint returns its Celery task ID; the relay polls the task-status route and only persists inventory hashes after indexing succeeds. Records are streamed live; only documents use the manual index endpoints.

## Cost reporting
| Method | Path | Notes |
|---|---|---|
| GET | `/mines/{mine_guid}/search/index/cost` | `?run_id=&group_by=run\|source_type\|item` -> `{total_usd, by_meter:{di_pages,embedding_tokens}, groups:[...]}` (view-all) |
| GET | `/mines/search/index/cost` | admin: cost across mines/runs by date range, group by mine/run; CSV export |
Bulk `dry_run` currently reports document and indexed-record counts, and returns `cost_estimate.available: false` because cost rates have not been configured. No monetary estimate is produced. Usage metering is returned by permits, but Core API cost persistence and cost endpoints are deferred until rates are configured.
