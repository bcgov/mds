import React from "react";
import { Progress, Space, Tag, Typography } from "antd";

export const formatRunTimestamp = (value: string | null | undefined) =>
  value ? new Date(value).toLocaleString() : "Not available";

interface IndexRunSummaryProps {
  status: string;
  statusLabel: string;
  statusColor: string;
  sources?: string[];
  itemsProcessed?: number;
  documentCount?: number;
  errorCount?: number;
  startedAt?: string | null;
  endedAt?: string | null;
  errorMessage?: string | null;
  batchId?: string | null;
  isWarning?: boolean;
}

const IndexRunSummary: React.FC<IndexRunSummaryProps> = ({
  status,
  statusLabel,
  statusColor,
  sources,
  itemsProcessed = 0,
  documentCount,
  errorCount,
  startedAt,
  endedAt,
  errorMessage,
  batchId,
  isWarning,
}) => {
  const percent = documentCount
    ? Math.min(100, Math.round((itemsProcessed / documentCount) * 100))
    : 0;
  return (
    <Space direction="vertical" size="small" className="index-run-summary">
      <Tag color={statusColor}>{statusLabel}</Tag>
      {batchId !== undefined && <Typography.Text>Batch: {batchId ?? "—"}</Typography.Text>}
      {sources && (
        <Typography.Text>
          Sources: {sources.map((source) => source.replace(/[_-]+/g, " ")).join(", ")}
        </Typography.Text>
      )}
      {startedAt !== undefined && (
        <Typography.Text>Started: {formatRunTimestamp(startedAt)}</Typography.Text>
      )}
      {status !== "running" && endedAt !== undefined && (
        <Typography.Text>Finished: {formatRunTimestamp(endedAt)}</Typography.Text>
      )}
      {documentCount !== undefined && (
        <>
          <Typography.Text>
            Progress: {itemsProcessed} of {documentCount}
          </Typography.Text>
          {status === "running" && <Progress percent={percent} status="active" size="small" />}
        </>
      )}
      {!!errorCount && <Typography.Text type="danger">{errorCount} failed</Typography.Text>}
      {errorMessage && (
        <Typography.Text type={isWarning ? "warning" : "danger"}>{errorMessage}</Typography.Text>
      )}
    </Space>
  );
};

export default IndexRunSummary;
