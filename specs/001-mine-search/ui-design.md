# UI Design: Search This Mine

Goal: reuse the NoW document search UI (itself a copy of Permit Condition Search) instead of building a third variant, and remove the duplication while we are there.

## What exists today (reusable as is)
- `mine/Permit/Search/components/`: `SearchBox`, `SearchResults` (already accepts `renderItem`, `selectors`, `headerControls`), `FilterDrawer`/`FacetFilters`, `MarkdownViewer`.
- `noticeOfWork/applications/search/NowApplicationDocumentSearch.tsx`: the shell. Index status badge, progress, cancel, "Last indexed", splash vs results switch, 16/8 results/AI-answer columns with an expand toggle, debounced search. All of it is hard-wired to `nowApplicationSearchSlice`.
- `NowApplicationDocumentSearchSplashScreen`: example query cards grouped by area.
- `NowDocumentResultItem`: file result row (preview/download via presigned URL).

## Approach
1. **Extract a generic shell** `components/search/ScopedAiSearch.tsx` from the NoW component. Props: `title`, a selectors/actions bundle (search, clear, index, cancel, status), `splash`, `renderItem`, `headerControls`, `indexPanel`, `answerFooter`. The NoW search becomes a thin wrapper (behaviour and existing tests unchanged). Mine search is a second thin wrapper. Permit Condition Search is left alone.
2. **Extract `IndexStatusBadge` / `LastIndexedLabel`** to `components/search/` (private functions in the NoW file today).
3. **Slice factory**: `createScopedSearchSlice(name, endpoints)` extracted from `nowApplicationSearchSlice` so `mineSearchSlice` does not copy the SSE reducer. The NoW slice's public selectors/thunks stay unchanged.
4. **Mine-specific parts only**: `MineSearch.tsx`, `MineSearchSplashScreen.tsx` (cards by mine record area), `MineSourceResultItem.tsx` (delegates to `NowDocumentResultItem` for files, `RecordResultItem` for records), `MineIndexPanel.tsx` (selector modal), bulk page.

## Layout (per ACs)
- New tab "Search this mine" (BETA tag) in `MineNavigation` behind `MINE_SEARCH`.
- Header: title + BETA tag, `MineIndexPanel` right-aligned.
- Empty state: caveat callout, search box, example cards grouped by record area (Permits & conditions, Reports, Contacts, Documents, Mine summary). Clicking a card runs the query.
- Results: ranked sources on the left, AI answer on the right (expandable), same 16/8 split as NoW.
- Answer panel: structured sections, "Based on N sources (X documents, Y records)", numbered citations, disclaimer footer.

## Improvements over the NoW UI
1. **Source-type chips** above the result list (Permits, Conditions, Reports, Documents ...), implemented with the existing facet mechanism using `source_type` as a facet. The ticket excludes filters, so this is limited to quick type chips; no saved or advanced filters.
2. **Citations link to results**: `[n]` in the answer scrolls to and highlights result n. NoW answers have no links back to sources.
3. **Two timestamps** ("Records live as of ...", "Documents last synced ...") plus per-source counts, replacing the single "Last indexed".
4. **Index selector instead of one button**: modal with source checklist (counts, last indexed per source) and mode (changed only / full).
5. **Never-indexed guidance**: if no documents are indexed, show an "Index documents to search them" call to action; record answers still work.
6. **Indexing-in-progress**: search stays usable over what is already indexed, with a banner "Results may be incomplete while indexing".
7. **Record result rows**: type icon, label, snippet and a deep link instead of a file preview.
8. **Query in the URL** (`?q=`) so a result view can be reloaded or shared; cleared on mine change.
9. **Accessibility**: aria-live region for loading/no-results/error; chips and citations keyboard reachable; labelled progress bar.
10. **Distinct states**: skeleton (loading), no results (suggest broader terms), error with retry, flag/permission denied.

## Bulk page (admin)
Separate route, reusing `IndexStatusBadge` and runs-table patterns: mine multi-select with quick filters, document source checklist, dry run, runs table with cancel/retry.

## Out of scope
Saved searches, advanced filters, cross-mine comparisons, feedback controls.
