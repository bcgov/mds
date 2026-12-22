# Quickstart: Search This Mine

1. Enable the flag: add `MINE_SEARCH` to core-api `Feature` and `common` featureFlag; enable locally via the existing flag mechanism (see `docs/feature_flags.md`).
2. Start stack (`make` / docker-compose per README) including `core-api`, `permits`, celery workers, redis, document-manager, db (Flyway runs migrations).
3. Open a mine → "Search this mine" tab.
4. Click "Index" → select document sources (default all) → start. Watch progress; "Documents last synced" updates. Record sources are live: edit a permit in Core and confirm "Records live as of" advances and the change is searchable (needs the existing PGSync service with the `mine_search_records` schema entry running, plus the relay). To run the local relay, provide the permits OAuth settings through a secure environment source and start `docker compose --profile mine-search up --build mine_search_relay` (use `-f docker-compose.M1.yaml` on M1).
5. Ask "What reports are required under permit X?" → expect ranked sources and cited answer for that mine only.
6. Bulk: open the bulk indexing page, pick two mines, dry-run, confirm, watch the runs table.
7. Cost: as an admin, open the bulk page runs table or call `GET /mines/{guid}/search/index/cost`; confirm per-mine and per-document totals match pages/tokens x rates, and a re-run of unchanged items adds $0.
8. Tests: `permits` pytest (index fields, filter injection), core-api pytest (collectors, resources, bulk), core-web Jest (tab, states, selector, bulk page); confirm NoW search tests still pass.
