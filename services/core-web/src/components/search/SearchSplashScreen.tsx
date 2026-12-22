import React, { ReactNode } from "react";
import { Card, Col, Row, Space, Typography } from "antd";
import SearchBox from "@/components/mine/Permit/Search/components/SearchBox";

export interface SearchSplashExampleGroup {
  title: string;
  queries: string[];
  icon?: ReactNode;
}

interface SearchSplashScreenProps {
  title?: ReactNode;
  description?: ReactNode;
  notice?: ReactNode;
  exampleGroups: SearchSplashExampleGroup[];
  loading: boolean;
  onSearch: (query: string) => void;
  onExampleSearch?: (query: string) => void;
  searchPlaceholder?: string;
}

const SearchSplashScreen: React.FC<SearchSplashScreenProps> = ({
  title,
  description,
  notice,
  exampleGroups,
  loading,
  onSearch,
  onExampleSearch,
  searchPlaceholder,
}) => (
  <div className="search-splash">
    {(title || description) && (
      <div className="search-splash__intro">
        {title && (
          <Typography.Title level={1} className="search-splash__title">
            {title}
          </Typography.Title>
        )}
        {description && (
          <Typography.Paragraph className="search-splash__description">
            {description}
          </Typography.Paragraph>
        )}
      </div>
    )}
    {notice && <div className="search-splash__notice">{notice}</div>}
    <div className="search-splash__search">
      <SearchBox
        onSearch={onSearch}
        loading={loading}
        size="large"
        placeholder={searchPlaceholder}
      />
    </div>
    {exampleGroups.length > 0 && (
      <>
        <Typography.Title level={4} className="search-splash__examples-title">
          Try these example searches
        </Typography.Title>
        <Row gutter={[16, 16]} className="search-splash__examples">
          {exampleGroups.map((group) => (
            <Col xs={24} sm={12} key={group.title}>
              <Card
                hoverable
                className="search-splash__example-card"
                title={
                  <Space size="small">
                    {group.icon}
                    <span>{group.title}</span>
                  </Space>
                }
              >
                <Space direction="vertical" size="small">
                  {group.queries.map((query) => (
                    <Typography.Link
                      key={query}
                      role="button"
                      tabIndex={0}
                      onClick={() => (onExampleSearch ?? onSearch)(query)}
                      onKeyDown={(event) => {
                        if (event.key === "Enter" || event.key === " ") {
                          event.preventDefault();
                          (onExampleSearch ?? onSearch)(query);
                        }
                      }}
                    >
                      {query}
                    </Typography.Link>
                  ))}
                </Space>
              </Card>
            </Col>
          ))}
        </Row>
      </>
    )}
  </div>
);

export default SearchSplashScreen;
