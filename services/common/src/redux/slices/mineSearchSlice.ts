import { createAppSlice } from "@mds/common/redux/createAppSlice";
import * as API from "@mds/common/constants/API";
import { ENVIRONMENT } from "@mds/common/constants/environment";
import { createRequestHeader } from "@mds/common/redux/utils/RequestHeaders";
import CustomAxios from "@mds/common/redux/customAxios";
import {
  MineSearchAnswer,
  MineSearchDocument,
  MineSearchResult,
  MineIndexSource,
} from "@mds/common/interfaces/search/mine-search.interface";
import {
  createScopedSearchSlice,
  ScopedSearchExecutor,
  SearchEventType,
} from "@mds/common/redux/slices/createScopedSearchSlice";

export const mineSearchReducerType = "mineSearch";

export interface MineIndexStatus {
  status: "never_run" | "running" | "success" | "partial" | "error" | "cancelled";
  run_id?: string;
  items_processed?: number;
  document_count?: number;
  record_count?: number;
  error_count?: number;
  last_run_start?: string | null;
  last_run_end?: string | null;
  percent?: number;
  error_message?: string | null;
}

interface MineSearchState {
  results: MineSearchResult | null;
  loading: boolean;
  documentLoading: boolean;
  aiLoading: boolean;
  query: string;
  mineGuid: string | null;
  error: string | null;
  indexStatus: MineIndexStatus | null;
  indexStatusLoading: boolean;
  indexStatusError: string | null;
  indexSources: MineIndexSource[];
  indexSourcesLoading: boolean;
  indexSourcesError: string | null;
  indexing: boolean;
  cancelling: boolean;
}

interface MineSearchPayload {
  mineGuid: string;
  query: string;
}

const initialState: MineSearchState = {
  results: null,
  loading: false,
  documentLoading: false,
  aiLoading: false,
  query: "",
  mineGuid: null,
  error: null,
  indexStatus: null,
  indexStatusLoading: false,
  indexStatusError: null,
  indexSources: [],
  indexSourcesLoading: false,
  indexSourcesError: null,
  indexing: false,
  cancelling: false,
};

let searchMinePayload: ScopedSearchExecutor<MineSearchPayload>;

const mineSearchSlice = createAppSlice({
  name: mineSearchReducerType,
  initialState,
  reducers: (create) => ({
    setMineQuery: create.reducer((state, action: { payload: string }) => {
      state.query = action.payload;
    }),
    updateMineSearchResults: create.reducer(
      (
        state,
        action: {
          payload: Pick<MineSearchResult, "documents"> & Pick<MineSearchResult, "facets">;
        }
      ) => {
        state.results = {
          documents: action.payload.documents,
          prompt: null,
          facets: action.payload.facets,
        };
      }
    ),
    updateMinePromptResults: create.reducer((state, action: { payload: MineSearchAnswer }) => {
      if (state.results) {
        state.results.prompt = action.payload;
      } else {
        state.results = { documents: [], prompt: action.payload };
      }
    }),
    setMineAiLoading: create.reducer((state, action: { payload: boolean }) => {
      state.aiLoading = action.payload;
    }),
    setMineSearchError: create.reducer((state, action: { payload: string | null }) => {
      state.error = action.payload;
    }),
    setMineDocumentLoading: create.reducer((state, action: { payload: boolean }) => {
      state.documentLoading = action.payload;
    }),
    clearMineSearch: create.reducer((state, action: { payload: string }) => {
      state.results = null;
      state.query = "";
      state.loading = false;
      state.documentLoading = false;
      state.aiLoading = false;
      state.error = null;
      state.indexStatus = null;
      state.indexStatusLoading = false;
      state.indexStatusError = null;
      state.indexSources = [];
      state.indexSourcesLoading = false;
      state.indexSourcesError = null;
      state.indexing = false;
      state.cancelling = false;
      state.mineGuid = action.payload;
    }),
    searchMine: create.asyncThunk(
      async (payload: MineSearchPayload, thunkApi) => searchMinePayload(payload, thunkApi),
      {
        pending: (state, action) => {
          state.loading = true;
          state.documentLoading = true;
          state.aiLoading = false;
          state.error = null;
          state.results = null;
          state.mineGuid = action.meta.arg.mineGuid;
          state.query = action.meta.arg.query;
        },
        fulfilled: (state) => {
          state.loading = false;
        },
        rejected: (state, action) => {
          state.loading = false;
          state.documentLoading = false;
          state.aiLoading = false;
          state.error = action.error.message || "Mine search failed.";
        },
      }
    ),
    fetchMineIndexStatus: create.asyncThunk(
      async (mineGuid: string) => {
        const response = await CustomAxios({
          errorToastMessage: "Failed to fetch mine indexing status",
        }).get(
          `${ENVIRONMENT.apiUrl}${API.MINE_SEARCH_INDEX_STATUS(mineGuid)}`,
          createRequestHeader()
        );
        return response.data as MineIndexStatus;
      },
      {
        pending: (state, action) => {
          if (state.mineGuid === action.meta.arg) {
            state.indexStatusLoading = true;
            state.indexStatusError = null;
          }
        },
        fulfilled: (state, action) => {
          if (state.mineGuid === action.meta.arg) {
            state.indexStatusLoading = false;
            state.indexStatus = action.payload;
          }
        },
        rejected: (state, action) => {
          if (state.mineGuid === action.meta.arg) {
            state.indexStatusLoading = false;
            state.indexStatusError =
              action.error.message || "Could not retrieve mine indexing status.";
          }
        },
      }
    ),
    fetchMineIndexSources: create.asyncThunk(
      async (mineGuid: string) => {
        const response = await CustomAxios({
          errorToastMessage: "Failed to fetch mine indexing sources",
        }).get(
          `${ENVIRONMENT.apiUrl}${API.MINE_SEARCH_INDEX_SOURCES(mineGuid)}`,
          createRequestHeader()
        );
        return response.data as MineIndexSource[];
      },
      {
        pending: (state, action) => {
          if (state.mineGuid === action.meta.arg) {
            state.indexSourcesLoading = true;
            state.indexSourcesError = null;
          }
        },
        fulfilled: (state, action) => {
          if (state.mineGuid === action.meta.arg) {
            state.indexSourcesLoading = false;
            state.indexSources = action.payload;
          }
        },
        rejected: (state, action) => {
          if (state.mineGuid === action.meta.arg) {
            state.indexSourcesLoading = false;
            state.indexSourcesError =
              action.error.message || "Could not retrieve mine indexing sources.";
          }
        },
      }
    ),
    startMineIndexing: create.asyncThunk(
      async (payload: { mineGuid: string; sourceTypes: string[]; mode: "changed" | "full" }) =>
        CustomAxios({ errorToastMessage: "Failed to start mine indexing" }).post(
          `${ENVIRONMENT.apiUrl}${API.MINE_SEARCH_INDEX(payload.mineGuid)}`,
          { source_types: payload.sourceTypes, mode: payload.mode },
          createRequestHeader()
        ),
      {
        pending: (state, action) => {
          if (state.mineGuid === action.meta.arg.mineGuid) state.indexing = true;
        },
        fulfilled: (state, action) => {
          if (state.mineGuid === action.meta.arg.mineGuid) state.indexing = false;
        },
        rejected: (state, action) => {
          if (state.mineGuid === action.meta.arg.mineGuid) state.indexing = false;
        },
      }
    ),
    cancelMineIndexing: create.asyncThunk(
      async (mineGuid: string) =>
        CustomAxios({ errorToastMessage: "Failed to cancel mine indexing" }).delete(
          `${ENVIRONMENT.apiUrl}${API.MINE_SEARCH_INDEX(mineGuid)}`,
          createRequestHeader()
        ),
      {
        pending: (state, action) => {
          if (state.mineGuid === action.meta.arg) state.cancelling = true;
        },
        fulfilled: (state, action) => {
          if (state.mineGuid === action.meta.arg) state.cancelling = false;
        },
        rejected: (state, action) => {
          if (state.mineGuid === action.meta.arg) state.cancelling = false;
        },
      }
    ),
  }),
  selectors: {
    selectMineSearchQuery: (state: MineSearchState): string => state.query,
    selectMineSearchResults: (state: MineSearchState): MineSearchResult | null => state.results,
    selectMineSearchLoading: (state: MineSearchState): boolean => state.loading,
    selectMineDocumentLoading: (state: MineSearchState): boolean => state.documentLoading,
    selectMineAiLoading: (state: MineSearchState): boolean => state.aiLoading,
    selectMineSearchError: (state: MineSearchState): string | null => state.error,
    selectMineIndexStatus: (state: MineSearchState): MineIndexStatus | null => state.indexStatus,
    selectMineIndexStatusLoading: (state: MineSearchState): boolean => state.indexStatusLoading,
    selectMineIndexStatusError: (state: MineSearchState): string | null => state.indexStatusError,
    selectMineIndexSources: (state: MineSearchState): MineIndexSource[] => state.indexSources,
    selectMineIndexSourcesLoading: (state: MineSearchState): boolean => state.indexSourcesLoading,
    selectMineIndexSourcesError: (state: MineSearchState): string | null => state.indexSourcesError,
    selectMineIndexing: (state: MineSearchState): boolean => state.indexing,
    selectMineCancelling: (state: MineSearchState): boolean => state.cancelling,
  },
});

searchMinePayload = createScopedSearchSlice<MineSearchPayload, string>({
  url: (payload) => `${ENVIRONMENT.apiUrl}${API.MINE_SEARCH(payload.mineGuid)}`,
  requestBody: (payload) => ({ query: payload.query }),
  beforeSearch: (payload, thunkApi) => {
    thunkApi.dispatch(mineSearchSlice.actions.setMineQuery(payload.query));
    return payload.mineGuid;
  },
  onMessage: (event, eventPayload, thunkApi, mineGuid) => {
    const state = thunkApi.getState() as { mineSearch: MineSearchState };
    if (state.mineSearch.mineGuid !== mineGuid) return;
    switch (event) {
      case SearchEventType.AI_START:
        thunkApi.dispatch(mineSearchSlice.actions.setMineAiLoading(true));
        break;
      case SearchEventType.DOCUMENTS:
        thunkApi.dispatch(
          mineSearchSlice.actions.updateMineSearchResults(
            eventPayload as Pick<MineSearchResult, "documents"> & Pick<MineSearchResult, "facets">
          )
        );
        thunkApi.dispatch(mineSearchSlice.actions.setMineDocumentLoading(false));
        break;
      case SearchEventType.PROMPT:
        thunkApi.dispatch(
          mineSearchSlice.actions.updateMinePromptResults(eventPayload as MineSearchAnswer)
        );
        break;
      case SearchEventType.AI_COMPLETE:
        thunkApi.dispatch(mineSearchSlice.actions.setMineAiLoading(false));
        break;
      case SearchEventType.ERROR:
        thunkApi.dispatch(
          mineSearchSlice.actions.setMineSearchError(
            (eventPayload as { message?: string }).message || "Mine search failed."
          )
        );
        thunkApi.dispatch(mineSearchSlice.actions.setMineDocumentLoading(false));
        thunkApi.dispatch(mineSearchSlice.actions.setMineAiLoading(false));
        break;
    }
  },
  setDocumentLoading: (thunkApi, value) =>
    thunkApi.dispatch(mineSearchSlice.actions.setMineDocumentLoading(value)),
  setAiLoading: (thunkApi, value) =>
    thunkApi.dispatch(mineSearchSlice.actions.setMineAiLoading(value)),
  errorLabel: "Mine search error",
});

export const {
  searchMine,
  fetchMineIndexStatus,
  setMineQuery,
  updateMineSearchResults,
  updateMinePromptResults,
  setMineAiLoading,
  setMineSearchError,
  setMineDocumentLoading,
  clearMineSearch,
  fetchMineIndexSources,
  startMineIndexing,
  cancelMineIndexing,
} = mineSearchSlice.actions;

export const {
  selectMineSearchQuery,
  selectMineSearchResults,
  selectMineSearchLoading,
  selectMineDocumentLoading,
  selectMineAiLoading,
  selectMineSearchError,
  selectMineIndexStatus,
  selectMineIndexStatusLoading,
  selectMineIndexStatusError,
  selectMineIndexSources,
  selectMineIndexSourcesLoading,
  selectMineIndexSourcesError,
  selectMineIndexing,
  selectMineCancelling,
} = mineSearchSlice.selectors;

export default mineSearchSlice.reducer;
