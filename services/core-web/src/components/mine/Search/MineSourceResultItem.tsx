import React, { useState } from "react";
import {
  AuditOutlined,
  DownOutlined,
  FileTextOutlined,
  SnippetsOutlined,
  UpOutlined,
} from "@ant-design/icons";
import { Button, Col, Descriptions, Row, Space, Tag, Typography } from "antd";
import { Link } from "react-router-dom";
import DocumentLink from "@mds/common/components/documents/DocumentLink";
import { MineSearchDocument } from "@mds/common/interfaces/search/mine-search.interface";
import MarkdownViewer from "@/components/mine/Permit/Search/components/MarkdownViewer";
import ArtifactImagePreview from "@/components/common/ArtifactImagePreview";
import { getMineSearchLink } from "./mineSearchLinks";
import {
  LONG_TEXT_LABELS,
  parseRecordContent,
  searchTerms,
  sourceTypeLabel,
  splitFields,
} from "./mineSearchFormat";

interface MineSourceResultItemProps {
  result: MineSearchDocument;
  query?: string;
}

const escapeRegExp = (value: string) => value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

const Highlighted: React.FC<{ text: string; terms: string[] }> = ({ text, terms }) => {
  if (!terms.length) return <>{text}</>;
  const pattern = new RegExp(`(${terms.map(escapeRegExp).join("|")})`, "gi");
  return (
    <>
      {text.split(pattern).map((part, index) =>
        index % 2 === 1 ? <mark key={index}>{part}</mark> : <span key={index}>{part}</span>
      )}
    </>
  );
};

const displayTitle = (sourceType: string, label: string) => {
  const typeLabel = sourceTypeLabel(sourceType);
  const keyword = typeLabel.toLowerCase().split(" ").pop() ?? "";
  return label.toLowerCase().includes(keyword) ? label : `${typeLabel} – ${label}`;
};

const MineSourceResultItem: React.FC<MineSourceResultItemProps> = ({ result, query }) => {
  const { meta, content } = result;
  const [isTableExpanded, setIsTableExpanded] = useState(false);
  const [showAllFields, setShowAllFields] = useState(false);
  const terms = searchTerms(query);
  const artifactType = typeof meta.artifact_type === "string" ? meta.artifact_type : undefined;
  const tableMarkdown =
    artifactType === "table" && typeof meta.artifact_table_markdown === "string"
      ? meta.artifact_table_markdown
      : undefined;
  const imageUrl = artifactType && meta.artifact_presigned_url ? meta.artifact_presigned_url : undefined;
  const caption = typeof meta.artifact_caption === "string" ? meta.artifact_caption : undefined;
  const summary = typeof meta.artifact_summary === "string" ? meta.artifact_summary : undefined;
  const hasArtifactContent = Boolean(imageUrl || tableMarkdown);
  const sourceType = meta.source_type || "record";
  const documentManagerGuid =
    meta.document_manager_guid || meta.artifact_document_manager_guid;
  const Icon = documentManagerGuid
    ? FileTextOutlined
    : sourceType.includes("permit")
      ? AuditOutlined
      : SnippetsOutlined;
  const sourceLabel = meta.source_label || meta.document_name || sourceTypeLabel(sourceType);
  const parsedRecord = documentManagerGuid ? null : parseRecordContent(content);
  const { primary, rest } = parsedRecord
    ? splitFields(sourceType, parsedRecord.fields)
    : { primary: [], rest: [] };
  const visibleFields = showAllFields ? [...primary, ...rest] : primary;
  const title = documentManagerGuid ? sourceLabel : displayTitle(sourceType, String(sourceLabel));
  const sourceLink = documentManagerGuid
    ? undefined
    : getMineSearchLink(sourceType, meta.source_guid, meta.mine_guid);

  return (
    <Row
      id={`mine-search-source-${meta.source_number}`}
      className="permit-search__result-item"
      gutter={[0, 8]}
    >
      <Col span={24}>
        <Row justify="space-between" align="middle">
          <Col>
            <Space>
              <Icon aria-hidden="true" />
              <Typography.Text strong>
                {sourceLink ? <Link to={sourceLink}>{title}</Link> : title}
              </Typography.Text>
            </Space>
          </Col>
          <Col>
            <Tag color="blue">{sourceTypeLabel(sourceType)}</Tag>
            {artifactType && <Tag color="purple">{sourceTypeLabel(artifactType)}</Tag>}
            {typeof meta.source_number === "number" && (
              <Tag color="geekblue">[{meta.source_number}]</Tag>
            )}
          </Col>
        </Row>
      </Col>
      {parsedRecord && (parsedRecord.mine || parsedRecord.permit) && (
        <Col span={24}>
          <Typography.Text type="secondary">
            {[parsedRecord.mine, parsedRecord.permit && `Permit ${parsedRecord.permit}`]
              .filter(Boolean)
              .join(" › ")}
          </Typography.Text>
        </Col>
      )}
      {parsedRecord && (
        <Col span={24}>
          <Descriptions size="small" column={{ xs: 1, md: 2 }} colon={false}>
            {visibleFields.map((field) => {
              const isLong = LONG_TEXT_LABELS.has(field.label.toLowerCase());
              return (
                <Descriptions.Item
                  key={field.label}
                  label={field.label}
                  span={isLong ? 2 : 1}
                  labelStyle={{ color: "rgba(0, 0, 0, 0.55)" }}
                >
                  {isLong ? (
                    <Typography.Paragraph
                      style={{ marginBottom: 0 }}
                      ellipsis={{ rows: 3, expandable: true, symbol: "more" }}
                    >
                      <Highlighted text={field.value} terms={terms} />
                    </Typography.Paragraph>
                  ) : (
                    <Highlighted text={field.value} terms={terms} />
                  )}
                </Descriptions.Item>
              );
            })}
          </Descriptions>
          {rest.length > 0 && (
            <Button
              type="link"
              className="btn--inline-link"
              aria-expanded={showAllFields}
              onClick={() => setShowAllFields((expanded) => !expanded)}
            >
              {showAllFields ? "Show fewer fields" : `Show all fields (${rest.length} more)`}
            </Button>
          )}
        </Col>
      )}
      {imageUrl && (
        <Col span={24} className="now-search__artifact-preview-image-wrap">
          <ArtifactImagePreview
            src={imageUrl}
            alt={`Artifact preview for ${sourceLabel}`}
            imageClassName="now-search__artifact-preview-image"
            wrapperClassName="now-search__artifact-preview-card"
          />
        </Col>
      )}
      {tableMarkdown && (
        <Col span={24} className="now-search__artifact-table">
          <Button
            type="link"
            className="btn--inline-link"
            aria-expanded={isTableExpanded}
            onClick={() => setIsTableExpanded((expanded) => !expanded)}
          >
            <span>{isTableExpanded ? "Hide table " : "Show formatted table "}</span>
            {isTableExpanded ? <UpOutlined /> : <DownOutlined />}
          </Button>
          {isTableExpanded && (
            <div
              className="now-search__artifact-table-content"
              style={{ maxHeight: 320, overflow: "auto" }}
            >
              <MarkdownViewer markdown={tableMarkdown} />
            </div>
          )}
        </Col>
      )}
      {(caption || summary) && (
        <Col span={24}>
          <Typography.Text type="secondary">
            {caption && (
              <>
                <strong>Caption:</strong> {caption}{" "}
              </>
            )}
            {summary && (
              <>
                <strong>Summary:</strong> {summary}
              </>
            )}
          </Typography.Text>
        </Col>
      )}
      {!hasArtifactContent && !summary && !parsedRecord && (
        <Col span={24}>
          <Typography.Paragraph type="secondary" ellipsis={{ rows: 4 }}>
            <Highlighted text={content} terms={terms} />
          </Typography.Paragraph>
        </Col>
      )}
      {documentManagerGuid && (
        <Col span={24}>
          <DocumentLink
            unstyled
            documentManagerGuid={documentManagerGuid}
            documentName={meta.source_label || meta.document_name || "Mine document"}
            truncateDocumentName={false}
            documentViewerLocation={
              typeof meta.artifact_page_number === "number"
                ? { pageNumber: meta.artifact_page_number }
                : undefined
            }
          />
        </Col>
      )}
    </Row>
  );
};

export default MineSourceResultItem;
