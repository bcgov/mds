import React from "react";
import {
  SafetyOutlined,
  EnvironmentOutlined,
  AuditOutlined,
  BuildOutlined,
} from "@ant-design/icons";
import { useAppDispatch } from "@mds/common/redux/rootState";
import { change } from "@mds/common/components/forms/form";
import { FORM } from "@mds/common/constants/forms";
import SearchSplashScreen, {
  SearchSplashExampleGroup,
} from "@/components/search/SearchSplashScreen";

const exampleGroups: SearchSplashExampleGroup[] = [
  {
    icon: <EnvironmentOutlined style={{ fontSize: "24px" }} />,
    title: "Environmental Management",
    queries: [
      "How must the Permittee monitor water quality and quantity on the mine site?",
      "What actions must be taken if excessive sediment-laden runoff is observed?",
      "How should the Permittee manage and control weeds on the site?",
    ],
  },
  {
    icon: <SafetyOutlined style={{ fontSize: "24px" }} />,
    title: "Safety & Compliance",
    queries: [
      "What inspections are required during rain events and the snowmelt period?",
      "What is the role of the Environmental Site Manager?",
      "What authority does the ESM have in implementing remedial actions?",
    ],
  },
  {
    icon: <BuildOutlined style={{ fontSize: "24px" }} />,
    title: "Technical Requirements",
    queries: [
      "What are the requirements for using sediment in reclamation activities?",
      "What are the requirements for new building foundation designs?",
      "What research must be conducted for closure water management?",
    ],
  },
  {
    icon: <AuditOutlined style={{ fontSize: "24px" }} />,
    title: "Monitoring & Research",
    queries: [
      "What is the purpose of the detailed monitoring program?",
      "How should revegetation and soil development be monitored?",
      "What parameters must be measured in water quality samples?",
    ],
  },
];

interface PermitConditionSearchSplashScreenProps {
  onSearch: (query: string) => void;
  loading: boolean;
}

const PermitConditionSearchSplashScreen: React.FC<PermitConditionSearchSplashScreenProps> = ({
  onSearch,
  loading,
}) => {
  const dispatch = useAppDispatch();

  return (
    <SearchSplashScreen
      description="Search across all permit conditions and get AI-powered insights. Try searching for specific requirements, locations, or environmental concerns."
      exampleGroups={exampleGroups}
      loading={loading}
      onSearch={onSearch}
      onExampleSearch={(queryText) => {
        dispatch(change(FORM.PERMIT_CONDITION_SEARCH, "search", queryText));
        onSearch(queryText);
      }}
      searchPlaceholder="Search permit conditions..."
    />
  );
};

export default PermitConditionSearchSplashScreen;
