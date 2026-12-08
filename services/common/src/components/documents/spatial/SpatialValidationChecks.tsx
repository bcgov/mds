import React, { FC } from "react";
import { Alert, Col, Row, Space, Tooltip } from "antd";
import {
  CheckCircleFilled,
  CloseCircleFilled,
  ExclamationCircleFilled,
  InfoCircleOutlined,
  MinusCircleFilled,
} from "@ant-design/icons";
import { ISpatialValidationChecks } from "@mds/common/interfaces/document/spatialBundle.interface";

interface SpatialValidationChecksProps {
  checks?: ISpatialValidationChecks | null;
  error?: string | null;
  columns?: 1 | 2;
}

export const CheckIcon: FC<{ value: boolean | null | undefined }> = ({ value }) => {
  if (value === true) {
    return <CheckCircleFilled style={{ color: "#52c41a" }} />;
  }
  if (value === false) {
    return <CloseCircleFilled style={{ color: "#ff4d4f" }} />;
  }
  return <MinusCircleFilled style={{ color: "#d9d9d9" }} />;
};

interface CheckItem {
  label: string;
  value: boolean | null | undefined;
  warning?: boolean;
  help?: React.ReactNode;
}

const GLOSSARY_URL = "https://apps.gov.bc.ca/pub/geomark/docs/glossary.html";

// Definitions quoted from the Geomark glossary
const glossaryHelp = (text: string) => (
  <div>
    <div>{text}</div>
    <a href={GLOSSARY_URL} target="_blank" rel="noopener noreferrer">
      Geomark glossary
    </a>
  </div>
);

const GEOMETRY_HELP = {
  isValid: glossaryHelp(
    "A geometry is valid if it meets the validity conditions for the given geometry type. For example, a linear ring must be simple. A polygon must consist of one outer boundary and zero or more inner boundaries, all of which must be simple. All inner boundaries must be contained within the outer boundary without touching."
  ),
  isSimple: glossaryHelp(
    "A simple geometry is closed and doesn\u2019t self-intersect or have self-tangent points."
  ),
  isRobust: glossaryHelp(
    "A geometry that has a minimum clearance of less than one millimetre is not robust. A geometry that is not robust will self-intersect when loaded into a spatial data store or application."
  ),
};

const PROJECTION_HELP = (
  <div>
    <div>BC Albers (EPSG:3005) is preferred. These also pass, with a warning:</div>
    <ul style={{ margin: "4px 0", paddingLeft: 18 }}>
      <li>WGS 84 (4326)</li>
      <li>Web Mercator (3587)</li>
      <li>NAD83 / UTM zones 7N–11N (26907–26911)</li>
      <li>WGS 84 / UTM zone 10N (32610)</li>
    </ul>
  </div>
);

const CheckLabel: FC<{ item: CheckItem }> = ({ item }) => (
  <Space>
    {item.warning && item.value === false ? (
      <ExclamationCircleFilled style={{ color: "#faad14" }} />
    ) : (
      <CheckIcon value={item.value} />
    )}
    <div>{item.label}</div>
    {item.help && (
      <Tooltip title={item.help}>
        <InfoCircleOutlined aria-label="info-circle" style={{ color: "#5a5a5a" }} />
      </Tooltip>
    )}
  </Space>
);

// A check is unknown (grey) when validation stopped before it could run.
const SpatialValidationChecks: FC<SpatialValidationChecksProps> = ({
  checks,
  error,
  columns = 2,
}) => {
  const safeChecks = checks || {};
  const hasRequiredFiles = safeChecks.missing_extensions
    ? safeChecks.missing_extensions.length === 0
    : null;

  const items: CheckItem[] = [
    { label: "Required files are present", value: hasRequiredFiles },
    { label: "File size greater than 0", value: safeChecks.file_size_gt_0 },
    { label: "Total geometry area greater than 0", value: safeChecks.total_area_gt_0 },
    { label: "Location is within BC", value: safeChecks.in_bc },
    {
      label: "Uses preferred BC Albers projection",
      value: safeChecks.bc_albers,
      warning: true,
      help: PROJECTION_HELP,
    },
    {
      label: "Geometry passes validation",
      value: safeChecks.isValid,
      help: GEOMETRY_HELP.isValid,
    },
    ...(safeChecks.isSimple == null
      ? []
      : [
          {
            label: "Geometry is simple",
            value: safeChecks.isSimple,
            warning: true,
            help: GEOMETRY_HELP.isSimple,
          },
        ]),
    ...(safeChecks.isRobust == null
      ? []
      : [
          {
            label: "Geometry is robust",
            value: safeChecks.isRobust,
            warning: true,
            help: GEOMETRY_HELP.isRobust,
          },
        ]),
  ];

  // Bundles that failed validation may have stopped before warnings were recorded.
  const derivedWarnings = items
    .filter((item) => item.warning && item.value === false)
    .map((item) =>
      item.label.includes("BC Albers")
        ? "BC Albers (EPSG:3005) is preferred."
        : `${item.label.replace("Geometry is", "Geometry is not")}.`
    );
  const warnings = safeChecks.warnings?.length ? safeChecks.warnings : derivedWarnings;

  return (
    <>
      <Row gutter={[16, 0]}>
        {items.map((item) => (
          <Col xs={24} md={columns === 1 ? 24 : 12} key={item.label}>
            <div style={{ padding: "6px 0", borderBottom: "1px solid #f0f0f0" }}>
              <CheckLabel item={item} />
            </div>
          </Col>
        ))}
      </Row>
      {warnings.length > 0 && (
        <Alert
          type="warning"
          showIcon
          message="Warnings"
          description={
            <ul style={{ margin: 0, paddingLeft: 20 }}>
              {warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          }
          style={{ marginTop: 8 }}
        />
      )}
      {error && (
        <Alert
          type="error"
          showIcon
          message="Errors"
          description={
            <ul style={{ margin: 0, paddingLeft: 20 }}>
              <li>{error}</li>
            </ul>
          }
          style={{ marginTop: 8 }}
        />
      )}
    </>
  );
};

export default SpatialValidationChecks;
