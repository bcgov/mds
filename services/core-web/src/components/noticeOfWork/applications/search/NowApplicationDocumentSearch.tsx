import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Button, Popconfirm, Progress, Segmented, Space, Tag, Tooltip, Typography } from "antd";
import { SyncOutlined } from "@ant-design/icons";
import { useAppDispatch, useAppSelector } from "@mds/common/redux/rootState";
import {
  clearNowSearch,
  cancelNowIndexing,
  fetchNowIndexingStatus,
  indexNowApplicationDocuments,
  NowIndexerStatus,
  searchNowApplicationDocuments,
  selectNowAiLoading,
  selectNowAllFacets,
  selectNowDocumentLoading,
  selectNowIndexerStatus,
  selectNowCancelling,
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
import IndexStatusDrawer from "@/components/search/IndexStatusDrawer";
import CoreButton from "@mds/common/components/common/CoreButton";
import { CoreTooltip } from "@/components/common/CoreTooltip";

interface NowApplicationDocumentSearchProps {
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

const getStatusPresentation = (status: NowIndexerStatus | null) => {
  const presentations = {
    never_run: { label: "Never indexed", badgeStatus: "default", tagColor: "default" },
    running: { label: "Indexing…", badgeStatus: "processing", tagColor: "processing" },
    success: { label: "Indexed", badgeStatus: "success", tagColor: "success" },
    error: { label: "Index error", badgeStatus: "error", tagColor: "error" },
    transientFailure: { label: "Index warning", badgeStatus: "warning", tagColor: "warning" },
    partial: { label: "Partially indexed", badgeStatus: "warning", tagColor: "warning" },
    cancelled: { label: "Index cancelled", badgeStatus: "default", tagColor: "default" },
  } as const;
  return presentations[status?.status ?? "never_run"] ?? presentations.never_run;
};

const NowApplicationDocumentSearch: React.FC<NowApplicationDocumentSearchProps> = ({
  nowApplicationGuid,
  noticeOfWork,
}) => {
  const dispatch = useAppDispatch();
  const { isFeatureEnabled } = useFeatureFlag();
  const results = useAppSelector(selectNowSearchResults);
  const loading = useAppSelector(selectNowSearchLoading);
  const aiLoading = useAppSelector(selectNowAiLoading);
  const indexing = useAppSelector(selectNowIndexing);
  const cancelling = useAppSelector(selectNowCancelling);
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
    () => dispatch(fetchNowIndexingStatus(nowApplicationGuid)),
    [dispatch, nowApplicationGuid]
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
  const isRunning = indexerStatus?.status === "running";
  const isIndexed = Boolean(indexerStatus && indexerStatus.status !== "never_run");
  const statusPresentation = getStatusPresentation(indexerStatus);
  const indexButton = (
    <Button
      icon={<SyncOutlined spin={indexing} />}
      className="margin-none"
      loading={indexing}
      onClick={() => dispatch(indexNowApplicationDocuments(nowApplicationGuid))}
    >
      {isIndexed ? "Re-Index Documents" : "Index Documents"}
    </Button>
  );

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
        <IndexStatusDrawer
          statusLabel={statusPresentation.label}
          badgeStatus={statusPresentation.badgeStatus}
          tagColor={statusPresentation.tagColor}
          title="Notice of Work indexing"
        >
          <Space direction="vertical" size="middle" style={{ width: "100%" }}>
            <Tag color={statusPresentation.tagColor}>{statusPresentation.label}</Tag>
            {indexerStatus?.status === "running" && (
              <Progress percent={indexerStatus.percent ?? 0} status="active" />
            )}
            {indexerStatus?.error_message && (
              <Typography.Text type="danger">{indexerStatus.error_message}</Typography.Text>
            )}
            <Space>
              {isRunning ? (
                <Popconfirm
                  title="Cancel indexing? This will stop the current indexing job. You can re-index at any time."
                  okText="Cancel indexing"
                  okButtonProps={{ danger: true }}
                  cancelText="Keep running"
                  onConfirm={() => dispatch(cancelNowIndexing(nowApplicationGuid))}
                >
                  <Tooltip title="Cancel Indexing">
                    <CoreButton
                      aria-label="Cancel"
                      loading={cancelling}
                      className="form-btn margin-none"
                      type="primary"
                      danger
                    >
                      Cancel
                    </CoreButton>
                  </Tooltip>
                </Popconfirm>
              ) : isIndexed ? (
                <Popconfirm
                  title="Re-index documents? This will re-scan all application documents."
                  onConfirm={() => dispatch(indexNowApplicationDocuments(nowApplicationGuid))}
                  okText="Re-index"
                  cancelText="Cancel"
                >
                  {indexButton}
                </Popconfirm>
              ) : (
                indexButton
              )}
              <CoreTooltip
                icon="question"
                title="This process downloads and analyzes all application documents to make their content searchable by the AI."
              />
            </Space>
            {indexerStatus?.last_run_end && (
              <Typography.Text type="secondary">
                Last indexed: {new Date(indexerStatus.last_run_end).toLocaleString()}
                {indexerStatus.document_count
                  ? ` · ${indexerStatus.document_count.toLocaleString()} documents`
                  : ""}
              </Typography.Text>
            )}
          </Space>
        </IndexStatusDrawer>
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
