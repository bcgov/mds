# Feature Specification: Search This Mine

**Feature Branch**: `001-mine-search`

**Created**: 2026-12-15

**Status**: Draft

**Input**: As a Core user viewing a mine record, I want to ask natural-language questions about that mine's records so I can quickly find and synthesize information without navigating multiple tabs or relying on keyword matching.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Ask questions about a mine's documents (Priority: P1)

A Core user opens a mine and uses a new "Search this mine" tab to ask a natural-language question. Ranked source results appear on the left and an AI answer with structured sections, source counts, citations and a disclaimer appears on the right.

**Why this priority**: Core value of the feature.

**Independent Test**: With a mine whose documents are indexed, submit a question and verify ranked results and a cited answer appear, restricted to that mine.

**Acceptance Scenarios**:

1. **Given** an indexed mine, **When** the user submits a question, **Then** ranked results from that mine only and an AI answer with citations and a disclaimer are shown.
2. **Given** no matching content, **When** the user searches, **Then** a no-results state is shown.
3. **Given** a search failure, **When** the user searches, **Then** an error state is shown.
4. **Given** the tab is open, **Then** a BETA tag and a caveat callout about coverage are visible.

---

### User Story 2 - Index a mine from the tab (Priority: P1)

The tab shows what is indexed, "Records live (as of …)" and "Documents last synced …" timestamps, and a re-index control with a selector for which sources to include (changed-only or full).

**Why this priority**: Search is only useful once content is indexed.

**Independent Test**: Trigger indexing for one mine, observe progress, completion and updated timestamp; cancel a run.

**Acceptance Scenarios**:

1. **Given** a mine with documents, **When** the user selects source types and starts indexing, **Then** progress is shown and the last indexed timestamp updates on completion.
2. **Given** indexing is in progress, **When** the user searches, **Then** an indexing-in-progress state is shown.
3. **Given** a running index, **When** the user cancels, **Then** the run stops and is marked cancelled.

---

### User Story 3 - Records beyond documents (Priority: P2)

Questions can also be answered from structured records: permits, permit amendments, permit conditions, required reports (with submissions and status), contacts, mine summary, and every type global search supports (mine, party, notices of departure, explosives permits, NoW applications).

**Independent Test**: Ask about a permit's status or a required report's due date and receive a cited answer drawn from record content.

**Acceptance Scenarios**:

1. **Given** an indexed mine, **When** the user asks about a permit condition, **Then** the answer cites the permit condition record with a link to it.

---

### User Story 4 - Empty state with example queries (Priority: P2)

Before searching, example query cards grouped by mine record area are shown; selecting one runs the query.

**Independent Test**: Open the tab, click an example card, and verify the query runs.

---

### User Story 5 - Bulk indexing across mines (Priority: P3)

A user selects many mines and source types, reviews a dry-run estimate, and starts indexing; a runs table shows status with cancel and retry-failed.

**Independent Test**: Select two mines, dry-run, confirm, and watch both runs complete.

**Acceptance Scenarios**:

1. **Given** a selection of mines, **When** the user runs a dry-run, **Then** per-mine and total counts are shown before confirmation.
2. **Given** started runs, **Then** each shows status and can be cancelled; failed runs can be retried.

### Edge Cases

- Re-indexing the same mine repeatedly (no cooldown; overlapping runs rejected, idempotent overwrite).
- Documents deleted after indexing no longer appear in answers.
- Spatial files are skipped.
- Query tries to name another mine or inject instructions; scope remains the current mine.
- Very large mines; per-run limits and bounded concurrency.

## Clarifications

### Session 2026-12-15
- Q: Who can see indexing cost figures? → A: Admins only (bulk page and cost API); not shown on the mine tab. (Assumed recommended option; user unavailable.)
- Q: Are answer-time (query) costs recorded as well as indexing costs? → A: Yes, in the same usage ledger with `phase=query`, keyed to mine and user; no spending cap in v1. (Assumed.)
- Q: Bulk/index limits? → A: Cooldown 10 min per mine, max 50 mines per bulk batch, concurrency 3, all configurable. (Assumed placeholder defaults confirmed.)
- Q: Usage ledger retention? → A: Kept indefinitely (small rows); revisit if volume grows. (Assumed.)

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: A "Search this mine" tab MUST appear in mine navigation for permitted users when the feature flag is on.
- **FR-002**: The tab MUST provide a search input, index status, last indexed timestamp, re-index control and a caveat callout.
- **FR-003**: The empty state MUST show example query cards grouped by mine record area.
- **FR-004**: Results MUST display ranked sources (left) and an AI answer panel (right).
- **FR-005**: AI answers MUST include structured sections, source counts, citations and a disclaimer.
- **FR-006**: The UI MUST handle loading, no-results, error and indexing-in-progress states.
- **FR-008**: Search MUST be limited to the current mine and available to all Core view-all users.
- **FR-009**: Indexed content MUST include all Mine Document types plus the record types listed in User Story 3; spatial files and deleted documents are excluded.
- **FR-010**: Users MUST be able to choose source types and mode (changed-only or full) when indexing a mine, and cancel a run.
- **FR-011**: A bulk indexing UI MUST allow selecting mines and source types, a dry-run estimate, running, cancelling and retrying.
- **FR-015**: Indexing and answer costs MUST be recorded as metered units priced from a rate table, attributable per mine, per source item and per run, and viewable by admins only (data-model: Cost tracking).
- **FR-016**: Limits (50 mines per bulk batch, concurrency 3) MUST be configuration values. There is no per-mine indexing cooldown; overlapping runs for the same mine MUST be rejected.
- **FR-012**: The tab MUST show a BETA tag.
- **FR-013**: Existing NoW application document search MUST continue to work unchanged.
- **FR-014**: Search MUST respect existing record-level permissions: a source is indexed, returned, cited or summarised only if the requesting Core user can already view that same record in Core today. Sources hidden or access-controlled elsewhere in Core (e.g. deleted or otherwise non-viewable records) MUST be excluded at indexing time, and the result and answer paths MUST re-verify the mine boundary. Any record-level rule discovered during planning is recorded in `research.md` and tested.

### Key Entities

- **Mine index run**: a mine-scoped indexing job with status, source types, counts, timestamps and trigger.
- **Searchable source**: a document or record belonging to a mine, with a source type, label and link.
- **Search result / answer**: ranked sources and a cited AI answer for one query.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every result and citation for a query belongs to the mine being viewed (zero cross-mine leakage in tests).
- **SC-003**: A user can go from opening the tab to a cited answer for an indexed mine in a single query.
- **SC-004**: Re-indexing a mine produces no duplicate sources.
- **SC-005**: Existing NoW document search tests continue to pass.
- **SC-007**: For any completed run, an admin can retrieve the total cost for the mine and for each indexed document.
- **SC-006**: No source the user cannot view elsewhere in Core appears in any result, citation or answer (verified by permission tests per source type).

## Assumptions

- Not included: NRIS inspection data, MMS legacy files/OCR, cross-mine analysis or detection of it, filters, saved searches, feedback controls, Minespace access.
- A single shared search index is used for NoW and mine search.
- All Core view-all users can search, index and bulk-index.
- Record content is streamed automatically (the existing PGSync process's mine-search Elasticsearch staging index plus relay), rendered to text and always embedded. Documents are indexed only by manual sync (button, bulk page or CLI).
