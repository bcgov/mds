import React, { useEffect, useMemo, useState } from "react";
import { Alert, Button, Space, Table, Tag, Typography } from "antd";
import * as API from "@mds/common/constants/API";
import { ENVIRONMENT } from "@mds/common/constants/environment";
import CustomAxios from "@mds/common/redux/customAxios";
import { createRequestHeader } from "@mds/common/redux/utils/RequestHeaders";

type DocumentStatus =
  | "pending"
  | "downloading"
  | "running"
  | "success"
  | "skipped"
  | "no_content"
  | "error"
  | "cancelled"
  | "not_processed"
  | "unknown";

interface RunDocument {
  item_key: string;
  document_manager_guid: string;
  document_name: string | null;
  source_type: string;
  status: DocumentStatus;
  error_message: string | null;
}

const documentStatusLabels: Record<DocumentStatus, string> = {
  pending: "Pending",
  downloading: "Downloading",
  running: "Indexing",
  success: "Indexed",
  skipped: "Unchanged",
  no_content: "No indexable content",
  error: "Failed",
  cancelled: "Cancelled",
  not_processed: "Not processed",
  unknown: "Outcome unknown",
};

const IndexRunDocuments: React.FC<{ runId: string; status: string }> = ({ runId, status }) => {
  const [documents, setDocuments] = useState<RunDocument[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refresh, setRefresh] = useState(0);
  const axios = useMemo(
    () => CustomAxios({ errorToastMessage: "Could not load indexing run documents" }),
    []
  );

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const response = await axios.get(
          `${ENVIRONMENT.apiUrl}${API.MINE_SEARCH_BULK_RUN(runId)}`,
          createRequestHeader()
        );
        if (active) {
          setDocuments((response.data as { documents: RunDocument[] | null }).documents);
          setError(null);
        }
      } catch (requestError) {
        if (active) {
          setError(
            requestError instanceof Error
              ? requestError.message
              : "Could not load indexing run documents."
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    const timer = status === "running" ? setInterval(load, 5000) : null;
    return () => {
      active = false;
      if (timer) clearInterval(timer);
    };
  }, [axios, runId, status, refresh]);

  return (
    <Space direction="vertical" style={{ width: "100%" }}>
      <Typography.Title level={3}>Document outcomes</Typography.Title>
      {error && (
        <Alert
          type="error"
          showIcon
          message={error}
          action={
            <Button onClick={() => setRefresh((value) => value + 1)}>Reload documents</Button>
          }
        />
      )}
      {!loading && !error && documents == null && (
        <Alert
          type="info"
          showIcon
          message={
            status === "running"
              ? "Preparing document list..."
              : "Document details were not recorded for this run. Start a new run to track individual outcomes."
          }
        />
      )}
      <Table<RunDocument>
        size="small"
        rowKey="item_key"
        loading={loading}
        dataSource={documents ?? []}
        pagination={{ pageSize: 10, showSizeChanger: true }}
        locale={{
          emptyText: status === "running" ? "Preparing document list..." : "No documents recorded",
        }}
        columns={[
          {
            title: "Document",
            dataIndex: "document_name",
            key: "document_name",
            render: (name, document) => name || document.document_manager_guid,
          },
          {
            title: "Document ID",
            dataIndex: "document_manager_guid",
            key: "document_manager_guid",
          },
          {
            title: "Source",
            dataIndex: "source_type",
            key: "source_type",
            render: (source: string) => source.replace(/[_-]+/g, " "),
          },
          {
            title: "State",
            dataIndex: "status",
            key: "status",
            filters: Object.entries(documentStatusLabels).map(([value, text]) => ({ value, text })),
            onFilter: (value, document) => document.status === value,
            render: (status: DocumentStatus) => (
              <Tag
                color={status === "error" ? "error" : status === "success" ? "success" : "default"}
              >
                {documentStatusLabels[status]}
              </Tag>
            ),
          },
          {
            title: "Details",
            dataIndex: "error_message",
            key: "error_message",
            render: (message: string | null) => message || "—",
          },
        ]}
      />
    </Space>
  );
};

export default IndexRunDocuments;
