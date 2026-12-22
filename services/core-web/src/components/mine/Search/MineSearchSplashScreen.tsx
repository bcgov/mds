import React from "react";
import SearchSplashScreen, {
  SearchSplashExampleGroup,
} from "@/components/search/SearchSplashScreen";

const exampleGroups: SearchSplashExampleGroup[] = [
  {
    title: "Permits & conditions",
    queries: ["What reclamation requirements apply?", "Summarize the latest permit conditions"],
  },
  {
    title: "Reports",
    queries: ["Which reports are overdue?", "Summarize recent technical reports"],
  },
  {
    title: "Contacts",
    queries: ["Who is the mine manager?", "Which organizations are associated with this mine?"],
  },
  {
    title: "Documents",
    queries: ["What do the latest inspection documents say?", "Find documents about tailings"],
  },
  {
    title: "Mine summary",
    queries: [
      "Summarize this mine's current status",
      "What commodities are associated with this mine?",
    ],
  },
];

interface MineSearchSplashScreenProps {
  onSearch: (query: string) => void;
  loading: boolean;
}

const MineSearchSplashScreen: React.FC<MineSearchSplashScreenProps> = ({ onSearch, loading }) => (
  <SearchSplashScreen
    description="Search this mine's records and indexed documents for answers about permits, reports, activities, and operations."
    exampleGroups={exampleGroups}
    loading={loading}
    onSearch={onSearch}
    searchPlaceholder="Search mine records and documents..."
  />
);

export default MineSearchSplashScreen;
