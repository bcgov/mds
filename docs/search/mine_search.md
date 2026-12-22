# Search This Mine

Search This Mine provides a mine-scoped search tab in Core Web, document
indexing, and live indexing of mine records through a PGSync queue sink.
Search streams ranked sources and an AI-generated answer scoped to the current
mine.

## Architecture

```mermaid
flowchart LR
    User --> Web["Core Web: Search This Mine"]
    Web -->|POST search; GET index status| API["Core API"]
    API -->|role + feature-flag checks; mine lookup| Service["MineSearchService"]
    Service -->|OAuth-proxied SSE| Permits["Permits mine-search API"]
    Permits -->|mandatory mine_guid filter| Search["Azure AI Search"]
    Permits -->|query embeddings and answer generation| OpenAI["Azure OpenAI"]
    Search --> Permits
    OpenAI --> Permits
    Permits -->|documents, answer, usage| Service
    Service -->|re-check hit and citation mine_guid| Web
    Permits -.->|document extraction and indexing tasks| DI["Document Intelligence"]
    Permits -.-> Redis["Redis task status"]
```

Core API authorizes the request, checks the `MINE_SEARCH` feature flag, and
resolves the mine from the URL. It proxies the request to the permits service,
which applies the mandatory mine filter before retrieval. Core API checks
returned hits and citations again before forwarding the SSE response.

## Search API and behavior

Core API exposes:

| Method | Path | Behavior |
| --- | --- | --- |
| `POST` | `/mines/{mine_guid}/search` | Streams `documents`, `ai_start`, `prompt`, `ai_complete`, and `error` SSE events. The trimmed query must contain 1–500 characters; users are limited to 30 requests per minute by default. |
| `GET` | `/mines/{mine_guid}/search/sources` | Lists registered document sources, current collector counts, rollup timestamps, and source status. |
| `POST` | `/mines/{mine_guid}/search/index` | Starts a `changed` or `full` indexing run for selected document sources; returns 202. |
| `GET` | `/mines/{mine_guid}/search/index/status` | Returns the latest Core API run status and permits task status. |
| `DELETE` | `/mines/{mine_guid}/search/index` | Cancels the active indexing run. |

Both routes require `core_view_all` and the `MINE_SEARCH` feature flag. Unknown
mines return 404. The mine scope comes from the URL; callers cannot replace it
with request data. The permits service applies the scope during retrieval, and
Core API rejects an answer if it detects a foreign-mine hit or citation.

The answer includes source counts, citations, and a disclaimer that it may be
incomplete. Search and indexing usage include metered units where available.
Cost rates and persisted cost reporting are deferred; the usage and rate tables
exist, but rates are not seeded.

## Search index fields

The NoW and mine document searches share the Azure AI Search index. Existing
NoW chunks may have null values for the mine-search fields.

| Field | Purpose |
| --- | --- |
| `id` | Deterministic chunk key. |
| `content` | Searchable text used for retrieval and answer context. |
| `now_application_guid` | NoW application scope; nullable for mine chunks. |
| `mine_guid` | Mine scope; mandatory filter for mine-search requests. |
| `source_type` | Category of the originating document or record. |
| `source_guid` | Source entity identifier. |
| `source_label` | Human-readable source label. |
| `record_id` | Record identifier used to locate or prune indexed content. |
| `as_of` | Source freshness timestamp. |
| `content_hash` | Content fingerprint used to detect changes. |
| `document_manager_guid` | Link to the original document. |
| `document_name`, `document_type`, `submitted_date` | NoW document display and filtering metadata. |
| `artifact_type`, `artifact_category`, `artifact_page_number` | Extracted artifact classification and location. |
| `artifact_bounding_box_*` | Coordinates for locating an artifact within a page. |
| `artifact_document_manager_guid` | Link to an extracted preview artifact. |
| `artifact_table_markdown`, `artifact_caption`, `artifact_summary` | Extracted content used for display and retrieval. |
| `embedding` | Vector representation used for hybrid retrieval. |

## Indexing status

The Core API has a file collector registry and Celery orchestration for
document indexing. The workflow hashes downloaded file contents, skips
unchanged items in `changed` mode, prunes removed items, uploads changed files
with configurable bounded download concurrency, and polls permits task status
with a stale-run guard. Indexing can be restarted immediately after a run ends,
but overlapping runs for the same mine are rejected. Download concurrency defaults
to three documents.
The source-list, index-start, status, and cancel routes are available for
registered document sources.

Records flow from the existing PGSync indexes (`mines`, `mine_permits`,
`permit_amendments`, `mine_reports`, `party_appointments`, `parties`,
`explosives_permits`, `notices_of_departure`, `now_applications`). The
`services/pgsync/mine_search_sink.py` entrypoint writes each document to
Elasticsearch as before, stores it in Redis and queues a
`mine_search.sync_record_document` Celery task on the `permits` queue. The
worker flattens the document into records, compares each record's
`content_hash` with the hash stored in Azure AI Search, embeds only changed
records and deletes records the document no longer produces (tracked per
document in Redis). This is separate from document indexing.
Document collectors exclude deleted, spatial, and foreign-mine documents.
Incident attachments are also excluded when their parent incident is deleted
or in the draft status hidden from Core view-all users.

For operator-triggered document runs, use `flask index-mines --mine-guid
<guid>` (repeat `--mine-guid` to select multiple mines), or explicitly pass
`--all` to process every non-deleted mine. Optional `--source-type` arguments
select document sources, and `--mode` accepts `changed` or `full`. Mines with active
runs are skipped.

The per-user search rate limit can be adjusted with
`MINE_SEARCH_REQUESTS_PER_MINUTE`.

## Table and image extraction

Mine documents go through the same Document Intelligence pipeline as NoW
documents. Tables and images are indexed as artifact chunks, and their binaries
(for example region images) are uploaded to Document Manager under
`permits/mine/{mine_guid}/artifacts/{document_manager_guid}` so chunks link to the
uploaded artifact. Upload failures are counted in the task's `artifact_uploads`
stats and do not fail the document.

## Archived MMS files

The "Archived MMS Files" tab reads objects under `mms-archive/<mine_no>/` in the
object store; they have no database rows. Document Manager owns this access:
`POST /archive/mines/<mine_no>/documents` lists the objects and idempotently
registers each as a `document` row (deterministic UUIDv5 per key). The
`mms_archive` collector in Core API calls it with client credentials during an
indexing run and then processes the returned guids like any other document, so
no Core API object-store access is needed.

- `MMS_ARCHIVE_PREFIX` (Document Manager, default `mms-archive/`) is the key prefix.
- `MINE_SEARCH_MMS_ARCHIVE_MAX_FILES` (Core API, default `500`) caps files per mine.
- Unsupported types (for example spatial files) are skipped.

## Bulk indexing

In Core Web, the wizard is under **Admin Dashboard → Mine Search → Bulk indexing**.
From a mine's indexing status drawer, administrators can open the same wizard with
that mine preselected. The wizard separates mine selection from document-source
and indexing-mode choices; dry runs and run history remain available on the page.
The status drawer's **View run results** link filters history to that mine and
opens the matching run's document outcomes.

Operators with `core_view_all` can use the bulk endpoints when `MINE_SEARCH` is
enabled:

| Method | Path | Behavior |
| --- | --- | --- |
| `GET` | `/mines/search/index/mine-picker` | Paged mine selection with text, region, major-mine, permit, and selected-mine filters. |
| `POST` | `/mines/search/index/bulk` | Starts a batch for selected mines or matching filters. Defaults to changed-only indexing and all registered document sources; batches are capped at 50 mines. |
| `GET` | `/mines/search/index/runs` | Lists paged indexing runs, optionally filtered by batch ID, status, and mine GUID. |
| `GET` | `/mines/search/index/runs/{run_id}` | Returns a run and its persisted document outcomes. |
| `DELETE` | `/mines/search/index/runs/{run_id}` | Cancels an active run. |
| `POST` | `/mines/search/index/runs/{run_id}/retry` | Retries the latest failed run in a bulk batch. |

Set `dry_run: true` on the bulk request to return selected mine IDs and
document/indexed-record counts without starting indexing. Cost estimates are
currently unavailable: the API explicitly returns
`cost_estimate.available: false` until rates are configured. Bulk indexing
dispatches at low queue priority and limits concurrent runs through a
configurable semaphore.

Expand an indexing run in Core Web to list every collected document, its name,
document-manager ID, source, state, and failure details. The document table is
paged and can be filtered by state. Open running runs refresh every five seconds.
Each document is dispatched as a separate permits task; outcomes are matched by
task ID and saved with the run, rather than inferred from the aggregate status.
Unchanged files are shown separately from indexed files. Documents that were not
processed or whose outcomes could not be confirmed are not shown as successful.
A failure in one document never aborts the run: download errors, a permits
rejection (for example a document that is already being indexed) and per-document
indexing failures only mark the affected documents as failed while the rest
continue. A run ends `partial` when some documents failed and `error` only when
none could be indexed. Permits skips duplicate document IDs within a request
(the same file listed under several sources) and rejects only busy documents.
Runs created before document tracking was added display an explicit
details-unavailable message; start a new run to collect document-level outcomes.
Apply migration `V2026.12.21.12.00` before deploying document tracking.

## Adding or changing a searchable record type

Record search is driven by two files that must agree:

1. **`services/pgsync/schema.json`** defines the Elasticsearch document for an index (tables, relationships, columns). An index opts in to mine search with `"mine_search": true`; the pgsync sink then also queues each document for the permits worker.
2. **`services/permits/app/pipelines/mine_search/templates/<index>.yaml`** maps that document to searchable records. One file per index, one or more `records` entries each.

A record entry (Jinja, sandboxed; `doc` is the pgsync document):

```yaml
index: explosives_permits
records:
  - source_type: explosives_permit
    type_label: Explosives permit
    mine_guid: "{{ doc.mine_guid }}"      # or use for_each to fan out
    id: "{{ doc.explosives_permit_id }}"
    guid: "{{ doc.explosives_permit_guid }}"
    source_label: "Explosives permit {{ doc.permit_number }}"
    deleted: doc.deleted_ind
    fields:
      - Status: "{{ doc.status }}"
```

Optional keys: `for_each` (expression; iterates, exposing `item`), `vars` (named expressions), `breadcrumb` (fields rendered first). Empty fields are skipped; lists, booleans and code-table objects are formatted automatically. Helpers: `money`, `permittee`, `site_property`, `active_security`, `mine_label`, `appointed_mines`, `condition_view`.

To add a field: extend `schema.json` if the data is not in the document yet, add a `fields` line to the template, update `tests/mine_search_samples.py` and regenerate the expected output in `tests/golden/mine_search_records.json`, then run `pytest tests/test_mine_search_templates.py`. After changing the schema shape, follow the pgsync README (recreate the index) and re-index. Changed record text re-embeds automatically because the content hash changes.

## Related documentation

- [Notice of Work Document Search](./now_document_search.md)
- [Mine search API and data-model design](../../specs/001-mine-search/)
