import React, { ReactNode, useState } from "react";
import { Card, Col, Layout, Row, Skeleton } from "antd";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { faCompress, faExpand } from "@fortawesome/pro-solid-svg-icons";
import SearchBox from "@/components/mine/Permit/Search/components/SearchBox";

interface ScopedAiSearchProps {
  className?: string;
  title: ReactNode;
  searchPlaceholder?: string;
  hasActiveSearch: boolean;
  loading: boolean;
  aiLoading: boolean;
  indexPanel?: ReactNode;
  headerControls?: ReactNode;
  splash: (onSearch: (query: string) => void, loading: boolean) => ReactNode;
  renderResults: (headerControls: ReactNode) => ReactNode;
  answer: ReactNode;
  answerFooter?: ReactNode;
  onSearch: (query: string) => void;
}

const ScopedAiSearch: React.FC<ScopedAiSearchProps> = ({
  className,
  title,
  searchPlaceholder = "Search...",
  hasActiveSearch,
  loading,
  aiLoading,
  indexPanel,
  headerControls,
  splash,
  renderResults,
  answer,
  answerFooter,
  onSearch,
}) => {
  const [isAIResponseExpanded, setIsAIResponseExpanded] = useState(false);
  const shouldShowSplash = !hasActiveSearch && !loading;

  return (
    <Layout className={`permit-search__layout ${className ?? ""}`}>
      <Layout.Content className="permit-search__content">
        {shouldShowSplash ? (
          <>
            <Row justify="space-between" align="middle" className="scoped-ai-search__splash-header">
              <Col>{title}</Col>
              <Col>{indexPanel}</Col>
            </Row>
            {splash(onSearch, loading)}
          </>
        ) : (
          <Row gutter={[16, 24]} style={{ width: "100%" }}>
            <Col span={24}>
              <Row justify="space-between" align="middle" className="scoped-ai-search__header">
                <Col>{title}</Col>
                <Col>{indexPanel}</Col>
              </Row>
            </Col>
            <Col span={24} className="scoped-ai-search__query">
              <SearchBox onSearch={onSearch} loading={loading} placeholder={searchPlaceholder} />
            </Col>
            <Col span={24}>
              <Row className="permit-search__results-container" gutter={[16, 0]}>
                <Col xs={24} lg={isAIResponseExpanded ? 8 : 16}>
                  {renderResults(headerControls)}
                </Col>
                <Col xs={24} lg={isAIResponseExpanded ? 16 : 8}>
                  <Card
                    title="AI-Generated Response"
                    loading={false}
                    className={`permit-search__ai-response ${
                      isAIResponseExpanded ? "permit-search__ai-response--expanded" : ""
                    }`}
                  >
                    <FontAwesomeIcon
                      icon={isAIResponseExpanded ? faCompress : faExpand}
                      onClick={() => setIsAIResponseExpanded(!isAIResponseExpanded)}
                      className="expand-button"
                      titleId="expand-button"
                      title={isAIResponseExpanded ? "Compress" : "Expand"}
                    />
                    {aiLoading ? <Skeleton active paragraph={{ rows: 3 }} /> : answer}
                    {answerFooter && (
                      <div className="scoped-ai-search__answer-footer">{answerFooter}</div>
                    )}
                  </Card>
                </Col>
              </Row>
            </Col>
          </Row>
        )}
      </Layout.Content>
    </Layout>
  );
};

export default ScopedAiSearch;
