import React from "react";
import { Alert } from "antd";
import {
  AimOutlined,
  FileSearchOutlined,
  EnvironmentOutlined,
  AuditOutlined,
} from "@ant-design/icons";
import SearchSplashScreen, {
  SearchSplashExampleGroup,
} from "@/components/search/SearchSplashScreen";

const exampleGroups: SearchSplashExampleGroup[] = [
  {
    icon: <AimOutlined style={{ fontSize: "24px" }} />,
    title: "Activities & Scope",
    queries: [
      "What is the timeline of the proposed activities?",
      "What activities are planned (e.g. drilling, trenching)?",
      "How much land disturbance is proposed?",
      "What approvals, permits or authorizations are identified or may be required?",
    ],
  },
  {
    icon: <EnvironmentOutlined style={{ fontSize: "24px" }} />,
    title: "Environment & Reclamation",
    queries: [
      "What environmental considerations are identified?",
      "What reclamation activities are planned?",
      "How will water runoff be managed?",
      "Are any environmental management or monitoring plans included?",
    ],
  },
  {
    icon: <AuditOutlined style={{ fontSize: "24px" }} />,
    title: "Engagement",
    queries: [
      "What indigenous engagement has been completed or documented?",
      "Are there any identified cultural or heritage considerations?",
    ],
  },
  {
    icon: <FileSearchOutlined style={{ fontSize: "24px" }} />,
    title: "Operations",
    queries: [
      "What equipment and machinery are proposed for the work?",
      "Are there any high-risk activities (e.g. blasting) proposed?",
    ],
  },
];

interface NowApplicationDocumentSearchSplashScreenProps {
  onSearch: (query: string) => void;
  loading: boolean;
}

const NowApplicationDocumentSearchSplashScreen: React.FC<
  NowApplicationDocumentSearchSplashScreenProps
> = ({ onSearch, loading }) => {
  return (
    <SearchSplashScreen
      description="Search across documents submitted with this Notice of Work application and get AI-powered answers. Try searching for specific plans, assessments, or operational details."
      notice={
        <Alert
          showIcon
          type="warning"
          message="Spatial files (for example, shapefiles) are not indexed."
        />
      }
      exampleGroups={exampleGroups}
      loading={loading}
      onSearch={onSearch}
      searchPlaceholder="Search application documents..."
    />
  );
};

export default NowApplicationDocumentSearchSplashScreen;
