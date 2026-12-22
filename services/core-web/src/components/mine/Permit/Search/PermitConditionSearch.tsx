import React, { useEffect, useMemo } from "react";
import { Typography } from "antd";
import SearchResults, { SelectedFilter } from "./components/SearchResults";
import MarkdownViewer from "./components/MarkdownViewer";
import { useAppDispatch, useAppSelector } from "@mds/common/redux/rootState";
import {
  selectSearchResults,
  selectSearchLoading,
  selectSearchQuery,
  selectSearchFilters,
  selectAiLoading,
  searchPermitConditions,
} from "@mds/common/redux/slices/permitSearchSlice";
import PermitConditionSearchSplashScreen from "./components/PermitConditionSearchSplashScreen";
import FormWrapper from "@mds/common/components/forms/FormWrapper";
import { FORM } from "@mds/common/constants/forms";
import { debounce } from "lodash";
import { change } from "@mds/common/components/forms/form";
import ScopedAiSearch from "@/components/search/ScopedAiSearch";

const PermitConditionSearch: React.FC = () => {
  const dispatch = useAppDispatch();
  const results = useAppSelector(selectSearchResults);
  const loading = useAppSelector(selectSearchLoading);
  const aiLoading = useAppSelector(selectAiLoading);
  const query = useAppSelector(selectSearchQuery);
  const selectedFilters = useAppSelector(selectSearchFilters);

  const debouncedSearch = useMemo(
    () =>
      debounce((searchQuery: string, filters: SelectedFilter[]) => {
        dispatch(searchPermitConditions({ query: searchQuery, filters }));
      }, 300),
    [dispatch]
  );

  useEffect(() => () => debouncedSearch.cancel(), [debouncedSearch]);

  useEffect(() => {
    dispatch(change(FORM.PERMIT_CONDITION_SEARCH, "search", query));
  }, [dispatch, query]);

  return (
    <ScopedAiSearch
      className="permit-condition-search"
      title={
        <Typography.Title level={1} style={{ marginBottom: 0 }}>
          Permit Condition Search
        </Typography.Title>
      }
      searchPlaceholder="Search permit conditions..."
      hasActiveSearch={Boolean(query || selectedFilters?.length > 0)}
      loading={loading}
      aiLoading={aiLoading}
      splash={(onSearch, splashLoading) => (
        <PermitConditionSearchSplashScreen
          onSearch={(searchQuery) => onSearch(searchQuery)}
          loading={splashLoading}
        />
      )}
      onSearch={(searchQuery) => debouncedSearch(searchQuery, selectedFilters)}
      renderResults={() => (
        <SearchResults onFilterChange={(filters) => debouncedSearch(query, filters)} />
      )}
      answer={results?.prompt?.answers?.map((result) => (
        <MarkdownViewer key={`prompt-${result.substring(0, 20)}`} markdown={result} />
      ))}
    />
  );
};

const PermitConditionSearchForm: React.FC = () => {
  return (
    <FormWrapper name={FORM.PERMIT_CONDITION_SEARCH} onSubmit={() => {}}>
      <PermitConditionSearch />
    </FormWrapper>
  );
};

export default PermitConditionSearchForm;
