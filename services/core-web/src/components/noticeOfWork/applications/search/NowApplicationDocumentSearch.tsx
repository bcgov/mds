import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Segmented, Typography } from "antd";
import { useAppDispatch, useAppSelector } from "@mds/common/redux/rootState";
import {
  clearNowSearch,
  fetchNowIndexingStatus,
  searchNowApplicationDocuments,
  selectNowAiLoading,
  selectNowAllFacets,
  selectNowDocumentLoading,
  selectNowIndexerStatus,
  selectNowIndexing,
  selectNowSearchFilters,
  selectNowSearchLoading,
  selectNowSearchQuery,
  selectNowSearchResults,
} from "@mds/common/redux/slices/nowApplicationSearchSlice";
import { debounce } from "lodash";

// Reuse the existing search UI sub-components from Permit Search — they are
// generic enough to work for any document search backed by the same SSE contract.
import SearchResults, {
  SelectedFilter,
} from "@/components/mine/Permit/Search/components/SearchResults";
import MarkdownViewer from "@/components/mine/Permit/Search/components/MarkdownViewer";
import NowApplicationDocumentSearchSplashScreen from "./NowApplicationDocumentSearchSplashScreen";
import NowDocumentResultItem from "./NowDocumentResultItem";
import { NowDocumentSearchResult } from "@mds/common/interfaces/search/facet-search.interface";
import { Feature } from "@mds/common/utils/featureFlag";
import { useFeatureFlag } from "@mds/common/providers/featureFlags/useFeatureFlag";
import ScopedAiSearch from "@/components/search/ScopedAiSearch";
import NowApplicationIndexPanel from "./NowApplicationIndexPanel";

interface NowApplicationDocumentSearchProps {
  mineGuid: string;
  nowApplicationGuid: string;
  // Used to tell which search results are archived files
  noticeOfWork?: {
    documents?: { mine_document?: { document_manager_guid?: string } }[];
    archived_documents?: { mine_document?: { document_manager_guid?: string } }[];
  };
}

type ArchivedFilter = "all" | "hide" | "only";

const ARCHIVED_FILTER_OPTIONS = [
  { label: "All files", value: "all" },
  { label: "Hide archived", value: "hide" },
  { label: "Only archived", value: "only" },
];

const toDocumentManagerGuids = (documents = []) =>
  documents.map((doc) => doc.mine_document?.document_manager_guid).filter(Boolean);

/**
 * Document search UI for a Notice of Work application.
 *
 * Structurally mirrors PermitConditionSearch but is scoped to a single NoW application:
 *   - Uses the nowApplicationSearch Redux slice (separate state namespace)
 *   - Passes nowApplicationGuid to every search thunk dispatch
 *   - Reuses all existing Permit Search sub-components (SearchBox, SearchResults,
 *     FilterDrawer, ResultItem, MarkdownViewer) — they are UI-agnostic
 *
 * The isolation guarantee lives in the backend. This component never passes
 * nowApplicationGuid as a filter to the query body — it goes in the URL path only.
 */
// Poll frequently while indexing is in progress so the progress bar moves smoothly.
const STATUS_POLL_INTERVAL_ACTIVE_MS = 2_000;

const NowApplicationDocumentSearch: React.FC<NowApplicationDocumentSearchProps> = ({
  mineGuid,
  nowApplicationGuid,
  noticeOfWork,
}) => {
  const dispatch = useAppDispatch();
  const { isFeatureEnabled } = useFeatureFlag();
  const results = useAppSelector(selectNowSearchResults);
  const loading = useAppSelector(selectNowSearchLoading);
  const aiLoading = useAppSelector(selectNowAiLoading);
  const indexing = useAppSelector(selectNowIndexing);
  const indexerStatus = useAppSelector(selectNowIndexerStatus);
  const query = useAppSelector(selectNowSearchQuery);
  const selectedFilters = useAppSelector(selectNowSearchFilters);
  const [archivedFilter, setArchivedFilter] = useState<ArchivedFilter>("all");

  // Only the NoW's own (non-vFCBC) files are indexed, and the NoW splits them into current and archived files, so hiding or only showing archived files limits the search to one of those lists.
  const currentDocumentManagerGuids = useMemo(
    () => toDocumentManagerGuids(noticeOfWork?.documents),
    [noticeOfWork?.documents]
  );
  const archivedDocumentManagerGuids = useMemo(
    () => toDocumentManagerGuids(noticeOfWork?.archived_documents),
    [noticeOfWork?.archived_documents]
  );
  const showArchivedFilter =
    isFeatureEnabled(Feature.NOW_FILE_MANAGEMENT) && archivedDocumentManagerGuids.length > 0;
  const getDocumentManagerGuids = (filter: ArchivedFilter) =>
    ({ all: undefined, hide: currentDocumentManagerGuids, only: archivedDocumentManagerGuids })[
      filter
    ];
  const documentManagerGuids = getDocumentManagerGuids(showArchivedFilter ? archivedFilter : "all");

  const refreshStatus = useCallback(
    () => dispatch(fetchNowIndexingStatus({ mineGuid, nowApplicationGuid })),
    [dispatch, mineGuid, nowApplicationGuid]
  );

  useEffect(() => {
    dispatch(clearNowSearch(nowApplicationGuid));
  }, [nowApplicationGuid]);

  // Fetch status on mount and whenever indexing is triggered.
  useEffect(() => {
    refreshStatus();
  }, [refreshStatus, indexing]);

  // Auto-poll only while the indexer is actually running, so progress bar
  // movement is visible. Once it settles into a terminal status, stop —
  // there's nothing left that will change until the user triggers another run.
  useEffect(() => {
    if (indexerStatus?.status !== "running") return;
    const timer = setInterval(refreshStatus, STATUS_POLL_INTERVAL_ACTIVE_MS);
    return () => clearInterval(timer);
  }, [indexerStatus?.status, refreshStatus]);

  const hasActiveSearch = Boolean(query || selectedFilters?.length > 0);

  const debouncedSearch = useMemo(
    () =>
      debounce((searchQuery: string, filters: SelectedFilter[]) => {
        dispatch(
          searchNowApplicationDocuments({
            nowApplicationGuid,
            query: searchQuery,
            filters,
            documentManagerGuids,
          })
        );
      }, 300),
    [nowApplicationGuid, documentManagerGuids]
  );

  // Stops a typed search that's still waiting from firing with the previous archived filter
  useEffect(() => () => debouncedSearch.cancel(), [debouncedSearch]);

  const handleArchivedFilterChange = (value: ArchivedFilter) => {
    // A typed search that's still waiting would otherwise fire with the previous archived filter
    debouncedSearch.cancel();
    setArchivedFilter(value);
    dispatch(
      searchNowApplicationDocuments({
        nowApplicationGuid,
        query,
        filters: selectedFilters,
        documentManagerGuids: getDocumentManagerGuids(value),
      })
    );
  };

  return (
    <ScopedAiSearch
      title={
        <Typography.Title level={1} style={{ marginBottom: 0 }}>
          Application Document Search
        </Typography.Title>
      }
      searchPlaceholder="Search application documents..."
      hasActiveSearch={hasActiveSearch}
      loading={loading}
      aiLoading={aiLoading}
      indexPanel={
        <NowApplicationIndexPanel mineGuid={mineGuid} nowApplicationGuid={nowApplicationGuid} />
      }
      headerControls={
        showArchivedFilter && (
          <Segmented
            aria-label="Archived files"
            options={ARCHIVED_FILTER_OPTIONS}
            value={archivedFilter}
            onChange={(value) => handleArchivedFilterChange(value as ArchivedFilter)}
          />
        )
      }
      splash={(onSearch, splashLoading) => (
        <NowApplicationDocumentSearchSplashScreen
          onSearch={(searchQuery) => onSearch(searchQuery)}
          loading={splashLoading}
        />
      )}
      onSearch={(searchQuery) => debouncedSearch(searchQuery, selectedFilters)}
      renderResults={(headerControls) => (
        <SearchResults
          onFilterChange={(filters) => debouncedSearch(query, filters)}
          headerControls={headerControls}
          renderItem={(result, onFilterClick, index) => {
            const nowResult = result as unknown as NowDocumentSearchResult;
            return (
              <NowDocumentResultItem
                result={nowResult}
                onFilterClick={onFilterClick}
                index={index}
                isArchived={
                  showArchivedFilter &&
                  archivedDocumentManagerGuids.includes(nowResult.meta.document_manager_guid)
                }
              />
            );
          }}
          selectors={{
            selectResults: selectNowSearchResults,
            selectFilters: selectNowSearchFilters,
            selectQuery: selectNowSearchQuery,
            selectDocumentLoading: selectNowDocumentLoading,
            selectAllFacets: selectNowAllFacets,
          }}
        />
      )}
      answer={results?.prompt?.answers?.map((answer) => (
        <MarkdownViewer key={`prompt-${answer.substring(0, 20)}`} markdown={answer} />
      ))}
    />
  );
};

export default NowApplicationDocumentSearch;
