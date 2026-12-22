import React from "react";
import { Alert, Button, Popconfirm, Space, Typography } from "antd";
import { useAppDispatch, useAppSelector } from "@mds/common/redux/rootState";
import {
  cancelNowIndexing,
  indexNowApplicationDocuments,
  NowIndexerStatus,
  selectNowCancelling,
  selectNowIndexerStatus,
  selectNowIndexing,
} from "@mds/common/redux/slices/nowApplicationSearchSlice";
import IndexStatusDrawer from "@/components/search/IndexStatusDrawer";
import IndexRunSummary from "@/components/search/IndexRunSummary";
import { Link } from "react-router-dom";
import * as routes from "@/constants/routes";
import AuthorizationWrapper from "@mds/common/wrappers/AuthorizationWrapper";
import * as Permission from "@/constants/permissions";

const statusLabel: Record<NowIndexerStatus["status"], string> = {
  never_run: "Never indexed",
  running: "Indexing",
  success: "Indexed",
  error: "Index error",
  partial: "Partly indexed",
  cancelled: "Cancelled",
};

const statusColor: Record<NowIndexerStatus["status"], string> = {
  never_run: "default",
  running: "processing",
  success: "success",
  error: "error",
  partial: "warning",
  cancelled: "default",
};

const badgeStatus: Record<
  NowIndexerStatus["status"],
  "default" | "processing" | "success" | "warning" | "error"
> = {
  never_run: "default",
  running: "processing",
  success: "success",
  error: "error",
  partial: "warning",
  cancelled: "default",
};

const runOutcome: Record<
  Exclude<NowIndexerStatus["status"], "never_run" | "running">,
  { type: "success" | "warning" | "error"; message: string }
> = {
  success: {
    type: "success",
    message: "The last indexing run completed successfully.",
  },
  error: {
    type: "error",
    message: "The last indexing run failed.",
  },
  partial: {
    type: "warning",
    message: "The last indexing run completed, but some documents failed.",
  },
  cancelled: {
    type: "warning",
    message: "The last indexing run was cancelled.",
  },
};

interface NowApplicationIndexPanelProps {
  mineGuid: string;
  nowApplicationGuid: string;
}

const NowApplicationIndexPanel: React.FC<NowApplicationIndexPanelProps> = ({
  mineGuid,
  nowApplicationGuid,
}) => {
  const dispatch = useAppDispatch();
  const status = useAppSelector(selectNowIndexerStatus);
  const indexing = useAppSelector(selectNowIndexing);
  const cancelling = useAppSelector(selectNowCancelling);
  const currentStatus = status?.status ?? "never_run";
  const isRunning = currentStatus === "running";
  const isIndexed = currentStatus !== "never_run" && !isRunning;

  const scope = { mineGuid, nowApplicationGuid };
  const handleIndex = () => dispatch(indexNowApplicationDocuments(scope));

  return (
    <IndexStatusDrawer
      statusLabel={statusLabel[currentStatus]}
      badgeStatus={badgeStatus[currentStatus]}
      tagColor={statusColor[currentStatus]}
      drawerClassName="now-index-status-drawer"
      title={<Typography.Text strong>Application document indexing</Typography.Text>}
    >
      <Space direction="vertical" size="middle" className="now-index-status-drawer__content">
        <Typography.Text type="secondary">
          Indexing is limited to documents attached to this Notice of Work application.
        </Typography.Text>
        {currentStatus === "never_run" && (
          <Alert
            type="info"
            showIcon
            message="These application documents have not been indexed yet."
          />
        )}
        {isRunning && (
          <Typography.Text role="status" aria-live="polite">
            Indexing is in progress. Search results may be incomplete.
          </Typography.Text>
        )}
        {currentStatus !== "never_run" && currentStatus !== "running" && (
          <Alert
            type={runOutcome[currentStatus].type}
            showIcon
            message={runOutcome[currentStatus].message}
            description={
              status?.error_count
                ? `${status.error_count} ${
                    status.error_count === 1 ? "document failed" : "documents failed"
                  }.`
                : undefined
            }
          />
        )}
        {currentStatus !== "never_run" && (
          <div className="now-index-status-drawer__run">
            <Typography.Text strong>{isRunning ? "Current run" : "Latest run"}</Typography.Text>
            <IndexRunSummary
              status={currentStatus}
              statusLabel={statusLabel[currentStatus]}
              statusColor={statusColor[currentStatus]}
              itemsProcessed={status?.items_processed}
              documentCount={status?.document_count}
              errorCount={status?.error_count}
              startedAt={status?.last_run_start}
              endedAt={status?.last_run_end}
              errorMessage={status?.error_message}
            />
            {status?.run_id && (
              <AuthorizationWrapper permission={Permission.ADMIN}>
                <Link
                  to={`${routes.ADMIN_MINE_SEARCH_INDEXING.dynamicRoute(
                    mineGuid
                  )}?${new URLSearchParams({
                    mine_guid: mineGuid,
                    run_id: status.run_id,
                  }).toString()}#indexing-runs`}
                >
                  View run details
                </Link>
              </AuthorizationWrapper>
            )}
          </div>
        )}
        {isRunning ? (
          <Popconfirm
            title="Cancel indexing for this Notice of Work?"
            okText="Cancel indexing"
            okButtonProps={{ danger: true }}
            cancelText="Keep running"
            onConfirm={() => dispatch(cancelNowIndexing(scope))}
          >
            <Button danger loading={cancelling} disabled={cancelling}>
              Cancel indexing
            </Button>
          </Popconfirm>
        ) : (
          <Space wrap>
            {isIndexed ? (
              <Popconfirm
                title="Re-index only documents attached to this Notice of Work application?"
                onConfirm={handleIndex}
                okText="Re-index"
                cancelText="Cancel"
              >
                <Button type="primary" loading={indexing}>
                  Re-index documents
                </Button>
              </Popconfirm>
            ) : (
              <Button type="primary" loading={indexing} onClick={handleIndex}>
                Index documents
              </Button>
            )}
          </Space>
        )}
      </Space>
    </IndexStatusDrawer>
  );
};

export default NowApplicationIndexPanel;
