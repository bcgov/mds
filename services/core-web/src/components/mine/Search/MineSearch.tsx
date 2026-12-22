import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Alert, Button, Empty, List, Space, Tag, Typography } from "antd";
import { useHistory, useLocation, useParams } from "react-router-dom";
import { useAppDispatch, useAppSelector } from "@mds/common/redux/rootState";
import {
  clearMineSearch,
  fetchMineIndexSources,
  fetchMineIndexStatus,
  searchMine,
  selectMineIndexStatus,
  selectMineAiLoading,
  selectMineDocumentLoading,
  selectMineSearchLoading,
  selectMineSearchQuery,
  selectMineSearchResults,
  selectMineSearchError,
} from "@mds/common/redux/slices/mineSearchSlice";
import { MineSearchDocument } from "@mds/common/interfaces/search/mine-search.interface";
import MarkdownViewer from "@/components/mine/Permit/Search/components/MarkdownViewer";
import MineSourceResultItem from "./MineSourceResultItem";
import MineSearchSplashScreen from "./MineSearchSplashScreen";
import MineIndexPanel from "./MineIndexPanel";
import ScopedAiSearch from "@/components/search/ScopedAiSearch";

const linkCitations = (markdown: string) =>
  markdown.replace(/\[(\d+)\](?!\()/g, "[$1](#mine-search-source-$1)");

const MineSearch: React.FC = () => {
  const { id: mineGuid } = useParams<{ id: string }>();
  const dispatch = useAppDispatch();
  const history = useHistory();
  const location = useLocation();
  const query = useAppSelector(selectMineSearchQuery);
  const results = useAppSelector(selectMineSearchResults);
  const loading = useAppSelector(selectMineSearchLoading);
  const documentLoading = useAppSelector(selectMineDocumentLoading);
  const aiLoading = useAppSelector(selectMineAiLoading);
  const error = useAppSelector(selectMineSearchError);
  const [selectedSourceType, setSelectedSourceType] = useState<string | null>(null);
  const initialized = useRef(false);
  const indexStatus = useAppSelector(selectMineIndexStatus);

  useEffect(() => {
    dispatch(clearMineSearch(mineGuid));
    dispatch(fetchMineIndexStatus(mineGuid));
    dispatch(fetchMineIndexSources(mineGuid));
    setSelectedSourceType(null);
    if (!initialized.current) {
      initialized.current = true;
      const initialQuery = new URLSearchParams(location.search).get("q")?.trim();
      if (initialQuery) {
        dispatch(searchMine({ mineGuid, query: initialQuery }));
      }
    } else {
      history.replace({ pathname: location.pathname, search: "" });
    }
  }, [mineGuid]);

  useEffect(() => {
    if (indexStatus?.status !== "running") return undefined;
    const intervalId = setInterval(() => dispatch(fetchMineIndexStatus(mineGuid)), 2000);
    return () => clearInterval(intervalId);
  }, [dispatch, indexStatus?.status, mineGuid]);

  const runSearch = useCallback(
    (rawQuery: string) => {
      const searchQuery = rawQuery.trim();
      if (!searchQuery) return;

      const params = new URLSearchParams(location.search);
      params.set("q", searchQuery);
      history.replace({
        pathname: location.pathname,
        search: `?${params.toString()}`,
      });
      setSelectedSourceType(null);
      dispatch(searchMine({ mineGuid, query: searchQuery }));
    },
    [dispatch, history, location.pathname, location.search, mineGuid]
  );

  const facets = results?.facets?.source_type ?? [];
  const sourceTypes = useMemo(() => facets.filter((facet) => facet.value), [facets]);
  const visibleDocuments = useMemo(
    () =>
      (results?.documents ?? []).filter(
        (document) => !selectedSourceType || document.meta.source_type === selectedSourceType
      ),
    [results?.documents, selectedSourceType]
  );
  const isDocumentResult = (document: MineSearchDocument) =>
    Boolean(document.meta.document_manager_guid) ||
    Boolean(document.meta.source_type?.includes("document"));
  const recordResults = visibleDocuments.filter((document) => !isDocumentResult(document));
  const documentResults = visibleDocuments.filter(isDocumentResult);
  const sourceCounts = results?.prompt?.source_counts ?? {};
  const totalSources = Object.values(sourceCounts).reduce((total, count) => total + count, 0);
  const documentSources = Object.entries(sourceCounts)
    .filter(([sourceType]) => sourceType.includes("document"))
    .reduce((total, [, count]) => total + count, 0);
  const recordSources = totalSources - documentSources;
  const answer = results?.prompt?.answer_markdown;

  const sourceTypeControls = (
    <Space wrap aria-label="Filter results by source type">
      {sourceTypes.map((facet) => (
        <Button
          key={facet.value}
          type={selectedSourceType === facet.value ? "primary" : "default"}
          aria-pressed={selectedSourceType === facet.value}
          onClick={() =>
            setSelectedSourceType((selected) => (selected === facet.value ? null : facet.value))
          }
        >
          {facet.value.replace(/[_-]+/g, " ")} ({facet.count})
        </Button>
      ))}
    </Space>
  );

  const statusMessage =
    loading || documentLoading || aiLoading
      ? "Searching mine sources and generating an answer."
      : error
        ? error
        : results?.documents.length === 0
          ? "No results found. Try broader search terms."
          : "";

  return (
    <ScopedAiSearch
      className="mine-search"
      title={
        <Typography.Title level={1} className="mine-search__title">
          Search this mine <Tag color="blue">BETA</Tag>
        </Typography.Title>
      }
      searchPlaceholder="Search mine records and documents..."
      hasActiveSearch={Boolean(query)}
      loading={loading}
      aiLoading={aiLoading}
      splash={(onSearch, splashLoading) => (
        <MineSearchSplashScreen onSearch={onSearch} loading={splashLoading} />
      )}
      onSearch={runSearch}
      headerControls={sourceTypeControls}
      indexPanel={<MineIndexPanel mineGuid={mineGuid} />}
      renderResults={(headerControls) => (
        <Space direction="vertical" style={{ width: "100%" }}>
          <div className="search-results__heading">
            <div>
              <Typography.Title level={3}>Search results</Typography.Title>
              <Typography.Text type="secondary">
                {visibleDocuments.length} {visibleDocuments.length === 1 ? "source" : "sources"}
                {selectedSourceType ? " shown" : " found"}
              </Typography.Text>
            </div>
            {headerControls}
          </div>
          <div role="status" aria-live="polite" aria-atomic="true">
            {statusMessage}
          </div>
          {error && <Alert type="error" showIcon message={error} />}
          {results?.documents.length === 0 && (
            <Alert
              type="info"
              showIcon
              message="Documents may need indexing before they appear in search."
              description="Mine records are available as they are indexed."
            />
          )}
          {documentLoading ? (
            <List loading dataSource={[]} renderItem={() => null} />
          ) : (
            <>
              {[
                { title: "Records", items: recordResults },
                { title: "Documents", items: documentResults },
              ]
                .filter((section) => section.items.length > 0)
                .map((section) => (
                  <section
                    key={section.title}
                    aria-label={`${section.title} (${section.items.length})`}
                    className="search-results__section"
                  >
                    <Typography.Title level={4}>
                      {section.title}{" "}
                      <Typography.Text type="secondary">({section.items.length})</Typography.Text>
                    </Typography.Title>
                    <List<MineSearchDocument>
                      className="search-results__list"
                      dataSource={section.items}
                      renderItem={(document) => (
                        <List.Item key={document.id}>
                          <MineSourceResultItem result={document} query={query} />
                        </List.Item>
                      )}
                    />
                  </section>
                ))}
              {visibleDocuments.length === 0 && <Empty description="No matching mine sources" />}
            </>
          )}
        </Space>
      )}
      answer={
        results?.prompt ? (
          <>
            <Typography.Text type="secondary" className="mine-search__answer-sources">
              Based on {totalSources} sources ({documentSources} documents, {recordSources} records)
            </Typography.Text>
            <MarkdownViewer markdown={linkCitations(answer ?? "")} />
          </>
        ) : null
      }
      answerFooter={
        results?.prompt ? (
          <Typography.Text type="secondary" className="mine-search__answer-disclaimer">
            AI-generated from indexed mine records. Verify important information in the linked
            source records.
          </Typography.Text>
        ) : null
      }
    />
  );
};

export default MineSearch;
