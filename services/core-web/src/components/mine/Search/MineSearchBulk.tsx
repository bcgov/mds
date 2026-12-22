import IndexRunSummary from "@/components/search/IndexRunSummary";
import IndexRunDocuments from "@/components/search/IndexRunDocuments";
import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Alert,
  Button,
  Card,
  Checkbox,
  Input,
  Radio,
  Select,
  Space,
  Spin,
  Steps,
  Table,
  Tag,
  Typography,
} from "antd";
import { ColumnsType } from "antd/lib/table";
import { Link, useHistory, useLocation, useParams } from "react-router-dom";
import * as API from "@mds/common/constants/API";
import { ENVIRONMENT } from "@mds/common/constants/environment";
import { MineIndexSource } from "@mds/common/interfaces/search/mine-search.interface";
import CustomAxios from "@mds/common/redux/customAxios";
import { createRequestHeader } from "@mds/common/redux/utils/RequestHeaders";

type IndexMode = "changed" | "full";
type RunStatus = "running" | "success" | "partial" | "error" | "cancelled";

interface MineOption {
  mine_guid: string;
  mine_no: string;
  mine_name: string;
  region: string | null;
  major_mine_ind: boolean;
}

interface MinePage {
  mines: MineOption[];
  page: number;
  per_page: number;
  total: number;
}

interface BulkRun {
  run_id: string;
  mine_guid: string;
  bulk_batch_id: string | null;
  status: RunStatus;
  source_types: string[];
  mode: IndexMode;
  document_count: number;
  record_count: number;
  items_processed: number;
  error_count: number;
  error_message: string | null;
  last_run_start: string | null;
  last_run_end: string | null;
}

interface RunsPage {
  runs: BulkRun[];
  page: number;
  per_page: number;
  total: number;
}

interface DryRunResult {
  mines: Array<{ mine_guid: string; doc_count: number; record_count: number }>;
  totals: { doc_count: number; record_count: number };
  cost_estimate: { available: boolean; reason?: string };
}

const statusColor: Record<RunStatus, string> = {
  running: "processing",
  success: "success",
  partial: "warning",
  error: "error",
  cancelled: "default",
};

const formatTimestamp = (value: string | null) =>
  value ? new Date(value).toLocaleString() : "Not available";

const MineSearchBulk: React.FC = () => {
  const history = useHistory();
  const location = useLocation();
  const { id: currentMineGuid } = useParams<{ id?: string }>();
  const runMineGuid = new URLSearchParams(location.search).get("mine_guid") ?? undefined;
  const initialRunId = new URLSearchParams(location.search).get("run_id");
  const [wizardStep, setWizardStep] = useState(currentMineGuid ? 1 : 0);
  const [mines, setMines] = useState<MineOption[]>([]);
  const [mineTotal, setMineTotal] = useState(0);
  const [minePage, setMinePage] = useState(1);
  const [queryInput, setQueryInput] = useState("");
  const [query, setQuery] = useState("");
  const [region, setRegion] = useState("");
  const [majorMine, setMajorMine] = useState<string>();
  const [hasPermits, setHasPermits] = useState<string>();
  const [selectedMineGuids, setSelectedMineGuids] = useState<string[]>(
    currentMineGuid ? [currentMineGuid] : []
  );
  const [sources, setSources] = useState<MineIndexSource[]>([]);
  const [selectedSources, setSelectedSources] = useState<string[]>([]);
  const [sourcesLoading, setSourcesLoading] = useState(false);
  const [mode, setMode] = useState<IndexMode>("changed");
  const [dryRun, setDryRun] = useState<DryRunResult | null>(null);
  const [mineLoading, setMineLoading] = useState(false);
  const [sourceError, setSourceError] = useState<string | null>(null);
  const [operationError, setOperationError] = useState<string | null>(null);
  const [bulkMessage, setBulkMessage] = useState<string | null>(null);
  const [operationLoading, setOperationLoading] = useState(false);
  const [runs, setRuns] = useState<BulkRun[]>([]);
  const [runTotal, setRunTotal] = useState(0);
  const [runPage, setRunPage] = useState(1);
  const [runStatus, setRunStatus] = useState<string>();
  const [expandedRunKeys, setExpandedRunKeys] = useState<string[]>(
    initialRunId ? [initialRunId] : []
  );
  const [runsLoading, setRunsLoading] = useState(false);
  const [activeRunId, setActiveRunId] = useState<string | null>(null);

  const axios = useMemo(
    () => CustomAxios({ errorToastMessage: "Mine bulk indexing request failed" }),
    []
  );
  const allSourcesSelected = sources.length > 0 && selectedSources.length === sources.length;

  const loadMines = useCallback(async () => {
    setMineLoading(true);
    setOperationError(null);
    try {
      const params = new URLSearchParams({
        page: String(minePage),
        per_page: "10",
      });
      if (query) params.set("q", query);
      if (region.trim()) params.set("region", region.trim());
      if (majorMine) params.set("major_mine_ind", majorMine);
      if (hasPermits) params.set("has_permits", hasPermits);
      if (currentMineGuid && !query && !region.trim() && !majorMine && !hasPermits) {
        params.set("mine_guid", currentMineGuid);
      }
      const response = await axios.get(
        `${ENVIRONMENT.apiUrl}${API.MINE_SEARCH_MINE_PICKER}?${params.toString()}`,
        createRequestHeader()
      );
      const result = response.data as MinePage;
      setMines(result.mines);
      setMineTotal(result.total);
    } catch (error) {
      setOperationError(error instanceof Error ? error.message : "Could not load mines.");
    } finally {
      setMineLoading(false);
    }
  }, [axios, currentMineGuid, hasPermits, majorMine, minePage, query, region]);

  const loadRuns = useCallback(async () => {
    setRunsLoading(true);
    try {
      const params = new URLSearchParams({
        page: String(runPage),
        per_page: "10",
      });
      if (runStatus) params.set("status", runStatus);
      if (runMineGuid) params.set("mine_guid", runMineGuid);
      const response = await axios.get(
        `${ENVIRONMENT.apiUrl}${API.MINE_SEARCH_BULK_RUNS}?${params.toString()}`,
        createRequestHeader()
      );
      const result = response.data as RunsPage;
      setRuns(result.runs);
      setRunTotal(result.total);
    } catch (error) {
      setOperationError(error instanceof Error ? error.message : "Could not load indexing runs.");
    } finally {
      setRunsLoading(false);
    }
  }, [axios, runMineGuid, runPage, runStatus]);

  useEffect(() => {
    loadMines();
  }, [loadMines]);

  useEffect(() => {
    loadRuns();
  }, [loadRuns]);

  useEffect(() => {
    const runId = new URLSearchParams(location.search).get("run_id");
    setExpandedRunKeys(runId ? [runId] : []);
    if (runId) setRunPage(1);
  }, [location.search]);

  useEffect(() => {
    if (location.hash === "#indexing-runs") {
      document
        .getElementById("indexing-runs")
        ?.scrollIntoView?.({ behavior: "smooth", block: "start" });
    }
  }, [location.hash]);

  useEffect(() => {
    setSelectedMineGuids(currentMineGuid ? [currentMineGuid] : []);
    setWizardStep(currentMineGuid ? 1 : 0);
  }, [currentMineGuid]);

  useEffect(() => {
    const timer = setInterval(() => {
      if (runs.some((run) => run.status === "running")) loadRuns();
    }, 5000);
    return () => clearInterval(timer);
  }, [loadRuns, runs]);

  useEffect(() => {
    let active = true;
    const fetchSources = async () => {
      setSourceError(null);
      const sourceMineGuid = selectedMineGuids[0];
      if (!sourceMineGuid) {
        setSources([]);
        setSelectedSources([]);
        setSourcesLoading(false);
        return;
      }
      setSources([]);
      setSelectedSources([]);
      setSourcesLoading(true);
      try {
        const response = await axios.get(
          `${ENVIRONMENT.apiUrl}${API.MINE_SEARCH_INDEX_SOURCES(sourceMineGuid)}`,
          createRequestHeader()
        );
        if (!active) return;
        const documentSources = (response.data as MineIndexSource[]).filter(
          (source) => source.kind === "document"
        );
        setSources(documentSources);
        setSelectedSources(documentSources.map((source) => source.source_type));
      } catch (error) {
        if (active) {
          setSourceError(
            error instanceof Error ? error.message : "Could not load document sources."
          );
        }
      } finally {
        if (active) {
          setSourcesLoading(false);
        }
      }
    };
    fetchSources();
    return () => {
      active = false;
    };
  }, [axios, selectedMineGuids]);

  const submitBulk = async (dryRunOnly: boolean) => {
    setOperationError(null);
    setBulkMessage(null);
    setDryRun(null);
    setOperationLoading(true);
    try {
      const response = await axios.post(
        `${ENVIRONMENT.apiUrl}${API.MINE_SEARCH_BULK}`,
        {
          mine_guids: selectedMineGuids,
          source_types: selectedSources,
          mode,
          dry_run: dryRunOnly,
        },
        createRequestHeader()
      );
      if (dryRunOnly) {
        setDryRun(response.data as DryRunResult);
      } else {
        const result = response.data as { run_ids: string[]; skipped: Array<unknown> };
        setBulkMessage(
          `Started ${result.run_ids.length} runs; skipped ${result.skipped.length} mines.`
        );
        await loadRuns();
      }
    } catch (error) {
      setOperationError(error instanceof Error ? error.message : "Bulk indexing request failed.");
    } finally {
      setOperationLoading(false);
    }
  };

  const runAction = async (run: BulkRun, action: "cancel" | "retry") => {
    setActiveRunId(run.run_id);
    setOperationError(null);
    try {
      if (action === "cancel") {
        await axios.delete(
          `${ENVIRONMENT.apiUrl}${API.MINE_SEARCH_BULK_RUN(run.run_id)}`,
          createRequestHeader()
        );
      } else {
        await axios.post(
          `${ENVIRONMENT.apiUrl}${API.MINE_SEARCH_BULK_RETRY(run.run_id)}`,
          {},
          createRequestHeader()
        );
      }
      await loadRuns();
    } catch (error) {
      setOperationError(error instanceof Error ? error.message : "Could not update this run.");
    } finally {
      setActiveRunId(null);
    }
  };

  const clearMineRunFilter = () => {
    const params = new URLSearchParams(location.search);
    params.delete("mine_guid");
    history.replace({
      pathname: location.pathname,
      search: params.toString() ? `?${params.toString()}` : "",
      hash: location.hash,
    });
  };

  const mineColumns: ColumnsType<MineOption> = [
    { title: "Mine No.", dataIndex: "mine_no", key: "mine_no", width: 140 },
    { title: "Mine name", dataIndex: "mine_name", key: "mine_name" },
    {
      title: "Region",
      dataIndex: "region",
      key: "region",
      width: 140,
      render: (value) => value || "—",
    },
    {
      title: "Major mine",
      dataIndex: "major_mine_ind",
      key: "major_mine_ind",
      width: 160,
      render: (value) => (value ? "Yes" : "No"),
    },
  ];

  const runColumns: ColumnsType<BulkRun> = [
    { title: "Mine", dataIndex: "mine_guid", key: "mine_guid" },
    {
      title: "Status",
      dataIndex: "status",
      key: "status",
      render: (status: RunStatus) => <Tag color={statusColor[status]}>{status}</Tag>,
    },
    { title: "Mode", dataIndex: "mode", key: "mode" },
    { title: "Documents", dataIndex: "document_count", key: "document_count" },
    { title: "Records", dataIndex: "record_count", key: "record_count" },
    {
      title: "Started",
      dataIndex: "last_run_start",
      key: "last_run_start",
      render: formatTimestamp,
    },
    {
      title: "Actions",
      key: "actions",
      render: (_value, run) => (
        <Space>
          {run.status === "running" && (
            <Button
              danger
              size="small"
              loading={activeRunId === run.run_id}
              onClick={() => runAction(run, "cancel")}
            >
              Cancel
            </Button>
          )}
          {run.status === "error" && (
            <Button
              size="small"
              loading={activeRunId === run.run_id}
              onClick={() => runAction(run, "retry")}
            >
              Retry
            </Button>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div className="mine-indexing-page">
      <div className="mine-indexing-page__content">
        <header className="mine-indexing-page__header">
          <div>
            <Typography.Text className="mine-indexing-page__eyebrow">
              ADMIN TOOLS / MINE SEARCH
            </Typography.Text>
            <Typography.Title level={1} className="mine-indexing-page__title">
              Index mine documents
            </Typography.Title>
            <Typography.Paragraph className="mine-indexing-page__description">
              Choose mines and document sources, preview the work, and monitor indexing runs.
            </Typography.Paragraph>
          </div>
          {currentMineGuid && (
            <Link
              className="mine-indexing-page__back-link"
              to={`/mine-dashboard/${currentMineGuid}/search`}
            >
              Back to mine search
            </Link>
          )}
        </header>

        {operationError && (
          <Alert
            className="mine-indexing-page__alert"
            type="error"
            showIcon
            message={operationError}
          />
        )}
        {bulkMessage && (
          <Alert
            className="mine-indexing-page__alert"
            type="success"
            showIcon
            message={bulkMessage}
          />
        )}
        {sourceError && (
          <Alert
            className="mine-indexing-page__alert"
            type="error"
            showIcon
            message={sourceError}
          />
        )}

        <Card className="mine-indexing-page__card">
          <Steps
            current={wizardStep}
            items={[{ title: "Select mines" }, { title: "Choose documents" }]}
            onChange={(step) => step === 0 && setWizardStep(step)}
          />
          <div className="mine-indexing-page__step">
            {wizardStep === 0 ? (
              <>
                <div className="mine-indexing-page__step-heading">
                  <div>
                    <Typography.Title level={2}>Choose mines</Typography.Title>
                    <Typography.Text type="secondary">
                      Select one or more mines to include in this indexing batch.
                    </Typography.Text>
                  </div>
                  <Tag color={selectedMineGuids.length ? "blue" : "default"}>
                    {selectedMineGuids.length} selected
                  </Tag>
                </div>
                <Space wrap className="mine-indexing-page__filters">
                  <Input.Search
                    aria-label="Search mines"
                    placeholder="Mine name or number"
                    value={queryInput}
                    onChange={(event) => setQueryInput(event.target.value)}
                    onSearch={(value) => {
                      setMinePage(1);
                      setQuery(value.trim());
                    }}
                    style={{ width: 280 }}
                  />
                  <Input
                    aria-label="Filter by region"
                    placeholder="Region"
                    value={region}
                    onChange={(event) => {
                      setMinePage(1);
                      setRegion(event.target.value);
                    }}
                    style={{ width: 150 }}
                  />
                  <Select
                    aria-label="Filter major mines"
                    allowClear
                    placeholder="Major mine"
                    value={majorMine}
                    onChange={(value) => {
                      setMinePage(1);
                      setMajorMine(value);
                    }}
                    style={{ width: 160 }}
                  >
                    <Select.Option value="true">Major mines</Select.Option>
                    <Select.Option value="false">Non-major mines</Select.Option>
                  </Select>
                  <Select
                    aria-label="Filter mines by permits"
                    allowClear
                    placeholder="Permits"
                    value={hasPermits}
                    onChange={(value) => {
                      setMinePage(1);
                      setHasPermits(value);
                    }}
                    style={{ width: 150 }}
                  >
                    <Select.Option value="true">Has permits</Select.Option>
                    <Select.Option value="false">No permits</Select.Option>
                  </Select>
                </Space>
                <Table<MineOption>
                  className="mine-indexing-page__table"
                  rowKey="mine_guid"
                  columns={mineColumns}
                  dataSource={mines}
                  loading={mineLoading}
                  rowSelection={{
                    selectedRowKeys: selectedMineGuids,
                    onChange: (keys) => setSelectedMineGuids(keys.map(String)),
                  }}
                  pagination={{
                    current: minePage,
                    pageSize: 10,
                    total: mineTotal,
                    onChange: setMinePage,
                  }}
                />
                <div className="mine-indexing-page__actions">
                  <Button
                    type="primary"
                    disabled={!selectedMineGuids.length}
                    onClick={() => setWizardStep(1)}
                  >
                    Choose documents
                  </Button>
                </div>
              </>
            ) : (
              <>
                <div className="mine-indexing-page__step-heading">
                  <div>
                    <Typography.Title level={2}>Choose documents to index</Typography.Title>
                    <Typography.Text type="secondary">
                      Select sources and decide whether to index changed documents or rebuild them.
                    </Typography.Text>
                  </div>
                  <Button type="default" onClick={() => setWizardStep(0)}>
                    Change mines
                  </Button>
                </div>
                <Tag className="mine-indexing-page__selection-summary">
                  {selectedMineGuids.length} {selectedMineGuids.length === 1 ? "mine" : "mines"}{" "}
                  selected
                </Tag>
                <Spin spinning={sourcesLoading}>
                  <Space direction="vertical" className="mine-indexing-page__source-options">
                    <Radio.Group
                      aria-label="Bulk indexing mode"
                      value={mode}
                      onChange={(event) => setMode(event.target.value)}
                    >
                      <Radio value="changed">Changed only</Radio>
                      <Radio value="full">Full re-index</Radio>
                    </Radio.Group>
                    {sources.length > 0 && (
                      <Checkbox
                        checked={allSourcesSelected}
                        indeterminate={selectedSources.length > 0 && !allSourcesSelected}
                        onChange={(event) =>
                          setSelectedSources(
                            event.target.checked ? sources.map((source) => source.source_type) : []
                          )
                        }
                      >
                        Select all document sources
                      </Checkbox>
                    )}
                    {sources.map((source) => (
                      <Checkbox
                        key={source.source_type}
                        checked={selectedSources.includes(source.source_type)}
                        onChange={(event) =>
                          setSelectedSources((current) =>
                            event.target.checked
                              ? [...current, source.source_type]
                              : current.filter((value) => value !== source.source_type)
                          )
                        }
                      >
                        {source.label}
                      </Checkbox>
                    ))}
                    {!sourcesLoading && !sourceError && sources.length === 0 && (
                      <Typography.Text type="secondary">
                        No document sources are available for the selected mine.
                      </Typography.Text>
                    )}
                  </Space>
                </Spin>
                <div className="mine-indexing-page__actions">
                  <Button
                    onClick={() => submitBulk(true)}
                    loading={operationLoading}
                    disabled={
                      !selectedMineGuids.length || !selectedSources.length || sourcesLoading
                    }
                  >
                    Dry run
                  </Button>
                  <Button
                    type="primary"
                    onClick={() => submitBulk(false)}
                    loading={operationLoading}
                    disabled={
                      !selectedMineGuids.length || !selectedSources.length || sourcesLoading
                    }
                  >
                    Start indexing
                  </Button>
                </div>
              </>
            )}

            {dryRun && (
              <div className="mine-indexing-page__dry-run">
                <Alert
                  type="info"
                  showIcon
                  message={`${dryRun.mines.length} mines · ${dryRun.totals.doc_count} documents · ${dryRun.totals.record_count} indexed records`}
                  description="Cost estimates are not available until search cost rates are configured."
                />
                <Table
                  size="small"
                  rowKey="mine_guid"
                  pagination={false}
                  dataSource={dryRun.mines}
                  columns={[
                    { title: "Mine", dataIndex: "mine_guid", key: "mine_guid" },
                    { title: "Documents", dataIndex: "doc_count", key: "doc_count" },
                    { title: "Indexed records", dataIndex: "record_count", key: "record_count" },
                  ]}
                />
              </div>
            )}
          </div>
        </Card>

        <Card
          id="indexing-runs"
          className="mine-indexing-page__runs-card"
          title={
            <div className="mine-indexing-page__runs-heading">
              <div>
                <Typography.Title level={2}>Indexing runs</Typography.Title>
                <Typography.Text type="secondary">
                  Review recent runs, investigate failures, or retry an unsuccessful run.
                </Typography.Text>
                {runMineGuid && (
                  <Tag
                    className="mine-indexing-page__run-filter"
                    color="blue"
                    closable
                    onClose={clearMineRunFilter}
                  >
                    This mine only
                  </Tag>
                )}
              </div>
              <Select
                aria-label="Filter runs by status"
                allowClear
                placeholder="All statuses"
                value={runStatus}
                onChange={(value) => {
                  setRunPage(1);
                  setRunStatus(value);
                }}
                style={{ width: 170 }}
              >
                {["running", "success", "partial", "error", "cancelled"].map((status) => (
                  <Select.Option key={status} value={status}>
                    {status}
                  </Select.Option>
                ))}
              </Select>
            </div>
          }
        >
          <Table<BulkRun>
            rowKey="run_id"
            columns={runColumns}
            dataSource={runs}
            loading={runsLoading}
            expandable={{
              expandedRowKeys: expandedRunKeys,
              onExpandedRowsChange: (keys) => setExpandedRunKeys(keys.map(String)),
              expandedRowRender: (run) => (
                <Space direction="vertical" style={{ width: "100%" }}>
                  <IndexRunSummary
                    status={run.status}
                    statusLabel={run.status}
                    statusColor={statusColor[run.status]}
                    batchId={run.bulk_batch_id}
                    sources={run.source_types}
                    itemsProcessed={run.items_processed}
                    documentCount={run.document_count}
                    errorMessage={run.error_message}
                    isWarning={run.status === "partial"}
                  />
                  <IndexRunDocuments runId={run.run_id} status={run.status} />
                </Space>
              ),
            }}
            pagination={{
              current: runPage,
              pageSize: 10,
              total: runTotal,
              onChange: setRunPage,
            }}
          />
        </Card>
      </div>
    </div>
  );
};

export default MineSearchBulk;
