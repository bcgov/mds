import React, { useEffect, useRef, useState } from "react";
import {
  Alert,
  Button,
  Popconfirm,
  Progress,
  Space,
  Spin,
  Tag,
  Typography,
} from "antd";
import { useAppDispatch, useAppSelector } from "@mds/common/redux/rootState";
import { Link, useHistory } from "react-router-dom";
import {
  cancelMineIndexing,
  fetchMineIndexSources,
  fetchMineIndexStatus,
  MineIndexStatus,
  selectMineCancelling,
  selectMineIndexSources,
  selectMineIndexSourcesError,
  selectMineIndexSourcesLoading,
  selectMineIndexStatus,
} from "@mds/common/redux/slices/mineSearchSlice";
import { MineIndexSource } from "@mds/common/interfaces/search/mine-search.interface";
import AuthorizationWrapper from "@mds/common/wrappers/AuthorizationWrapper";
import * as routes from "@/constants/routes";
import * as Permission from "@/constants/permissions";
import IndexStatusDrawer from "@/components/search/IndexStatusDrawer";

const formatTimestamp = (value: string | null | undefined) =>
  value ? new Date(value).toLocaleString() : "Not available";

const latestTimestamp = (sources: MineIndexSource[], field: "last_indexed" | "records_as_of") => {
  const timestamps = sources
    .map((source) => source[field])
    .filter((value): value is string => Boolean(value))
    .sort((left, right) => new Date(right).getTime() - new Date(left).getTime());
  return timestamps[0] ?? null;
};

const statusColor: Record<MineIndexStatus["status"], string> = {
  never_run: "default",
  running: "processing",
  success: "success",
  partial: "warning",
  error: "error",
  cancelled: "default",
};

const statusLabel: Record<MineIndexStatus["status"], string> = {
  never_run: "Never indexed",
  running: "Indexing",
  success: "Indexed",
  partial: "Partially indexed",
  error: "Index error",
  cancelled: "Cancelled",
};

const badgeStatus: Record<
  MineIndexStatus["status"],
  "default" | "processing" | "success" | "warning" | "error"
> = {
  never_run: "default",
  running: "processing",
  success: "success",
  partial: "warning",
  error: "error",
  cancelled: "default",
};

interface MineIndexPanelProps {
  mineGuid: string;
}

const MineIndexPanel: React.FC<MineIndexPanelProps> = ({ mineGuid }) => {
  const dispatch = useAppDispatch();
  const history = useHistory();
  const indexStatus = useAppSelector(selectMineIndexStatus);
  const sources = useAppSelector(selectMineIndexSources);
  const sourcesLoading = useAppSelector(selectMineIndexSourcesLoading);
  const sourcesError = useAppSelector(selectMineIndexSourcesError);
  const cancelling = useAppSelector(selectMineCancelling);
  const [operationError, setOperationError] = useState<string | null>(null);
  const previousStatus = useRef(indexStatus?.status);

  const documentsLastIndexed = latestTimestamp(sources, "last_indexed");
  const recordsAsOf = latestTimestamp(sources, "records_as_of");
  const progressPercent = Math.min(
    100,
    Math.max(
      0,
      indexStatus?.percent ??
        (indexStatus?.document_count
          ? Math.round(((indexStatus.items_processed ?? 0) / indexStatus.document_count) * 100)
          : 0)
    )
  );
  const currentStatus = indexStatus?.status ?? "never_run";
  const runOutcome = {
    success: {
      type: "success" as const,
      message: "The last indexing run completed successfully.",
    },
    partial: {
      type: "warning" as const,
      message: "The last indexing run completed with some errors.",
    },
    error: {
      type: "error" as const,
      message: "The last indexing run failed.",
    },
    cancelled: {
      type: "warning" as const,
      message: "The last indexing run was cancelled.",
    },
  } as const;

  useEffect(() => {
    if (
      previousStatus.current === "running" &&
      indexStatus?.status &&
      indexStatus.status !== "running"
    ) {
      dispatch(fetchMineIndexSources(mineGuid));
    }
    previousStatus.current = indexStatus?.status;
  }, [dispatch, indexStatus?.status, mineGuid]);

  const refreshIndexData = () => {
    dispatch(fetchMineIndexStatus(mineGuid));
    dispatch(fetchMineIndexSources(mineGuid));
  };

  const handleCancel = async () => {
    setOperationError(null);
    try {
      await dispatch(cancelMineIndexing(mineGuid)).unwrap();
      refreshIndexData();
    } catch (error) {
      setOperationError(error instanceof Error ? error.message : "Could not cancel mine indexing.");
    }
  };

  return (
    <IndexStatusDrawer
      statusLabel={statusLabel[currentStatus]}
      badgeStatus={badgeStatus[currentStatus]}
      tagColor={statusColor[currentStatus]}
      triggerClassName="mine-search__status-trigger"
      drawerClassName="mine-search__index-drawer"
      title={
        <div className="mine-search__index-drawer-heading">
          <Typography.Text strong>Mine source coverage</Typography.Text>
          <AuthorizationWrapper permission={Permission.ADMIN}>
            <Link to={routes.ADMIN_MINE_SEARCH_INDEXING.dynamicRoute(mineGuid)}>
              Bulk indexing
            </Link>
          </AuthorizationWrapper>
        </div>
      }
    >
      <Space direction="vertical" size="middle" className="mine-search__index-details">
        <Space wrap size="middle">
          <Typography.Text>Records live as of: {formatTimestamp(recordsAsOf)}</Typography.Text>
          <Typography.Text>
            Documents last synced: {formatTimestamp(documentsLastIndexed)}
          </Typography.Text>
        </Space>
        <Spin spinning={sourcesLoading}>
          {sources.length > 0 && (
            <Space wrap aria-label="Mine source counts">
              {sources.map((source) => (
                <Tag key={source.source_type}>
                  {source.label}: {source.count.toLocaleString()}
                </Tag>
              ))}
            </Space>
          )}
        </Spin>
        {currentStatus === "running" && (
          <Space direction="vertical" size={0}>
            <Typography.Text role="status" aria-live="polite">
              Results may be incomplete while indexing.
            </Typography.Text>
            {indexStatus?.document_count !== undefined && (
              <Typography.Text type="secondary">
                {indexStatus.items_processed ?? 0} of {indexStatus.document_count} documents
                processed.
              </Typography.Text>
            )}
          </Space>
        )}
        {currentStatus === "never_run" && (
          <Alert type="info" showIcon message="Mine documents have not been indexed yet." />
        )}
        {currentStatus !== "running" && currentStatus !== "never_run" && (
          <Alert
            className="mine-search__run-outcome"
            type={runOutcome[currentStatus].type}
            showIcon
            message={runOutcome[currentStatus].message}
            description={
              <Space direction="vertical" size={4}>
                {indexStatus?.error_count ? (
                  <Typography.Text>
                    {indexStatus.error_count}{" "}
                    {indexStatus.error_count === 1 ? "document failed" : "documents failed"}.
                  </Typography.Text>
                ) : null}
                {indexStatus?.last_run_end && (
                  <Typography.Text type="secondary">
                    Completed {formatTimestamp(indexStatus.last_run_end)}
                  </Typography.Text>
                )}
                {indexStatus?.run_id && (
                  <AuthorizationWrapper permission={Permission.ADMIN}>
                    <Link
                      to={`${routes.ADMIN_MINE_SEARCH_INDEXING.dynamicRoute(
                        mineGuid
                      )}?${new URLSearchParams({
                        mine_guid: mineGuid,
                        run_id: indexStatus.run_id,
                      }).toString()}#indexing-runs`}
                    >
                      View run results
                    </Link>
                  </AuthorizationWrapper>
                )}
              </Space>
            }
          />
        )}
        {operationError && <Alert type="error" showIcon message={operationError} />}
        {sourcesError && <Alert type="error" showIcon message={sourcesError} />}
        <Space wrap>
          {currentStatus === "running" && (
            <>
              <Progress
                percent={progressPercent}
                status="active"
                size="small"
                style={{ width: 180 }}
                aria-label="Mine document indexing progress"
              />
              <AuthorizationWrapper permission={Permission.ADMIN}>
                <Popconfirm
                  title="Cancel mine indexing?"
                  onConfirm={handleCancel}
                  okText="Cancel indexing"
                  cancelText="Keep indexing"
                >
                  <Button danger loading={cancelling} disabled={cancelling}>
                    Cancel
                  </Button>
                </Popconfirm>
              </AuthorizationWrapper>
            </>
          )}
          <AuthorizationWrapper permission={Permission.ADMIN}>
            <Button
              type="primary"
              disabled={currentStatus === "running"}
              onClick={() => history.push(routes.ADMIN_MINE_SEARCH_INDEXING.dynamicRoute(mineGuid))}
            >
              Index documents
            </Button>
          </AuthorizationWrapper>
        </Space>
      </Space>
    </IndexStatusDrawer>
  );
};

export default MineIndexPanel;
