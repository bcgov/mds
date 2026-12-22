# Research: Search This Mine

## R1. Reuse the NoW document search stack (decision)
- Permits service already provides Azure AI Search index, Document Intelligence extraction, embeddings, Celery per-document tasks, Redis task tracking and an SSE search/answer endpoint scoped by `now_application_guid`. Core API proxies it (`NowApplicationSearchService`), tracks runs (`NowApplicationDocumentIndexRun`) and polls status. Core Web has the search shell.
- Decision: extend, don't fork. Shared index (user decision); add `source_type`, `source_guid`, `source_label`, `record_id`; make `now_application_guid` nullable; mandatory filter becomes `mine_guid` for mine routes. `mine_guid` is already stored and filterable.

## R2. Records: Azure AI Search with embeddings (decision)
- Records are rendered to deterministic text and indexed like chunks (no OCR). Global search (PGSync → Elasticsearch) was evaluated: always fresh but BM25-only, immutable mappings, no vectors, and not reachable from the permits service. Not used for retrieval or as the record source (see R7).
- v1 record types: permits, amendments, conditions, required reports (+submissions/status), contacts/party appointments, mine summary, plus global-search types (mine, party, notice of departure, explosives permit, NoW application).

## R3. Record-level permissions (finding)
- Core access is role-based (`requires_role_view_all` = `core_view_all`). Mine documents carry `deleted_ind`; no per-document restriction was found in `MineDocument`. The Core incidents list also hides soft-deleted and draft (`status_code='DFT'`) incidents from non-Minespace callers, so incident attachments must be excluded when their parent incident is hidden.
- Decision: permissions = role gate on every endpoint + mine from path + exclusion at collection of deleted/spatial/non-viewable items + prune on delete. Any per-record rule found in implementation per collector must be added to that collector with a test. Query-time mine filter is injected server-side and re-verified on returned hits (hit `mine_guid` must equal path guid; otherwise dropped).

## R5. Bulk indexing
- Per-mine runs are Celery orchestration tasks (not inline requests, unlike NoW's inline per-document upload). Bulk creates one run per mine on a low-priority queue with a global concurrency cap, dry-run counts, per-mine cooldown. Same role gate (`view_all`) by decision, mitigated by caps, confirmation, audit log.

## R6. Risks
- Index schema change in shared index: additive fields only; old NoW chunks have null new fields (reads tolerate).
- Document Intelligence cost/time at mine scale: changed-only default, size limits, caps.
- Mine summary/aggregate questions: derived facts in record text + summary record; BM25/semantic limits documented in caveat.

## R7. Non-document (record) indexing pipeline and the role of PGSync
**What PGSync is today**: `services/pgsync` runs `bootstrap` + a daemon that replicates Postgres changes (logical replication slot + triggers) into Elasticsearch per `schema.json`. Its only consumer is global search (`ElasticSearchService`/`global_search_service.py`). The permits service and Azure AI Search never read it.

**Why it is not the record pipeline**
1. Coverage gap: PGSync indexes only mine, party (+address), mine_party_appt, permit (+mine), explosives_permit, mine_document (metadata), notice_of_departure, now_application. It has NO permit amendments, permit conditions, required reports/submissions/due dates, incidents, variances, etc. - the very records AC #8 requires.
2. Shape: ES documents are column projections built for keyword lookup (names, numbers, status codes), not narrative text; many fields are codes needing joins to descriptions. Rendering for an LLM needs full model access.
3. Mapping rigidity: adding record types means new indices plus per-environment bootstrap (README); changing existing ones requires delete + resync.
4. Destination mismatch: chunks need embeddings in Azure AI Search; ES has no vectors and Elasticsearch would need a second retrieval path to merge (user decision: single shared Azure index).
5. Authorization/deletion parity: Core API models already encode `deleted_ind`, joins and status logic; re-implementing in ES projections risks drift.

**Decision**: record rendering is pull-based from Core API models (SQLAlchemy), not from ES. PGSync stays global-search-only and unmodified. Core API owns the pipeline: adapter -> RecordItem (text, hash) -> permits `/index/records` -> embed -> Azure Search.

**Existing permit-condition pipeline (finding)**: conditions already have their own Azure index fed by `export_permit_conditions` (CSV with hierarchy: step_path, parent/sibling/child ids) -> blob -> Azure indexer (`bulk_export_and_index_permit_conditions`). Decision: reuse the export's condition-tree/text-building helpers (`cli_commands/export_permit_conditions.py`) inside the permit_condition record adapter, but write chunks to the shared index; do not couple to the separate condition index or its indexer.

**Pipeline stages (per mine run)**
1. Collect: each adapter lists records for the mine (excluding deleted/ended-as-per-rule) and renders deterministic text with a `content_hash` and `item_key` (`{source_type}:{record_id}`).
2. Diff: compare against `mine_document_index_item`; changed/new keys proceed (`full` mode sends all); keys in the table but no longer present are scheduled for prune.
3. Send: batches of <=50 RecordItems to permits `POST /mine_search/{mine_guid}/index/records` (Celery task per batch, same Redis tracking as documents).
4. Permits: split any text over the token limit (condition sections first, then paragraphs), embed in batches via Azure OpenAI, upsert with deterministic IDs; no Document Intelligence.
5. Prune: `POST .../index/prune` with removed item keys; delete rows from item table.
6. Finalise: update item hashes + rollup `last_indexed`, run status.

**Freshness model**: superseded by R7b (records are streamed live by a dedicated PGSync staging index; documents are manual). The earlier pull-based/nightly-delta and "PGSync rejected" notes were removed.

## R7b. Revised decision: PGSync staging index and relay for records
Supersedes the 'PGSync stays global-search-only' decision above for **records** (documents stay manual and file-based).
- Records: add a `mine_search_records` entry to the existing multi-index PGSync schema. It writes to a dedicated Elasticsearch staging index with its own index-derived replication slot and checkpoint namespace; a relay reads the staging index and sends batches to permits `index/records` -> render -> embed (always) -> upsert/delete in the shared Azure AI Search index. This retains PGSync's native Elasticsearch behavior without adding another PGSync process.
- Deployment trade-off: the current startup script bootstraps every configured index, resetting checkpoints and causing a full resync of existing indices when this entry is deployed. Reusing the current process is preferred, and this one-time resync is accepted.
- Documents: manual Index button / bulk / CLI only (OCR and embeddings are the expensive step).
- Existing global-search indices and their consumers remain unchanged.
- Risks: `schema.json` changes need re-bootstrap; the relay adds operational surface; rendering moves from Core API to permits (condition category/status descriptions are joined in staging; other code lookups may still need bundled data or a Core API call).
- Freshness caveat: 'Records live (as of {records_as_of}); documents last synced {last_indexed}'.

### T020 spike outcome: no supported custom sink in PGSync 7.0.5
The repository pins PGSync 7.0.5 in [`services/pgsync/Dockerfile`](../../services/pgsync/Dockerfile). Reviewing the tagged upstream implementation found:

- `Sync.__init__` constructs `SearchClient()` directly rather than accepting a sink/client dependency ([`sync.py`](https://github.com/toluaina/pgsync/blob/7.0.5/pgsync/sync.py#L115)). The `bin/pgsync` entrypoint calls `sync.main()` directly ([`bin/pgsync`](https://github.com/toluaina/pgsync/blob/7.0.5/bin/pgsync)).
- `SearchClient.bulk` delegates to Elasticsearch/OpenSearch bulk helpers, while `_search` scans the search index ([`search_client.py`](https://github.com/toluaina/pgsync/blob/7.0.5/pgsync/search_client.py#L100), [`search_client.py`](https://github.com/toluaina/pgsync/blob/7.0.5/pgsync/search_client.py#L218)).
- `Sync` calls both `search_client.bulk` and `search_client._search` while processing changes. The `_search` calls resolve root documents after related-table changes, so replacing only `bulk` would not preserve PGSync's incremental update behavior ([`sync.py`](https://github.com/toluaina/pgsync/blob/7.0.5/pgsync/sync.py#L600), [`sync.py`](https://github.com/toluaina/pgsync/blob/7.0.5/pgsync/sync.py#L800), [`sync.py`](https://github.com/toluaina/pgsync/blob/7.0.5/pgsync/sync.py#L843)).
- The plugin interface transforms documents and exposes optional auth; it does not provide a sink/bulk hook ([`plugin.py`](https://github.com/toluaina/pgsync/blob/7.0.5/pgsync/plugin.py#L15), [`plugin.py`](https://github.com/toluaina/pgsync/blob/7.0.5/pgsync/plugin.py#L93)).

It is technically possible to monkey-patch or fork PGSync's internal `SearchClient`, but that is not a supported extension point and would also require reimplementing its index-backed root resolution and delete handling. The implementation therefore uses the ES-staging relay fallback, not a custom PGSync sink. PGSync physically removes rows from its staging index for database deletes rather than exposing a relay tombstone; the relay/reconcile work must compare its persisted key inventory with the current staging keys to detect removals. Soft-deleted rows arrive as updates and must be excluded by the record renderer.
