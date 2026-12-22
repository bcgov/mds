import React from "react";
import { render, screen, fireEvent, waitFor, act } from "@testing-library/react";
import { Provider } from "react-redux";
import { configureStore } from "@reduxjs/toolkit";
import { MemoryRouter } from "react-router-dom";
import NowApplicationDocumentSearch from "./NowApplicationDocumentSearch";
import nowApplicationSearchReducer from "@mds/common/redux/slices/nowApplicationSearchSlice";
import customAxios from "@mds/common/redux/customAxios";
import * as nowApplicationSearchSlice from "@mds/common/redux/slices/nowApplicationSearchSlice";

// Mock dependencies
jest.mock("@mds/common/redux/customAxios", () => {
  const mock = {
    get: jest.fn(),
    post: jest.fn(),
    delete: jest.fn(),
  };
  return jest.fn(() => mock);
});

const mockAxios = customAxios() as jest.Mocked<any>;

jest.mock("@/components/mine/Permit/Search/components/SearchBox", () => ({ onSearch }) => (
  <div data-testid="mock-search-box">
    SearchBox
    <button onClick={() => onSearch("typed query")}>Type a search</button>
  </div>
));
jest.mock("@/components/mine/Permit/Search/components/SearchResults", () => (props) => (
  <div data-testid="mock-search-results">
    SearchResults
    {props.headerControls}
    <button onClick={() => props.onFilterChange([])}>Apply filters</button>
    {props.renderItem?.(
      { id: "result-1", content: "", score: 1, meta: { document_manager_guid: "archived-guid" } },
      jest.fn(),
      0
    )}
  </div>
));
jest.mock("./NowDocumentResultItem", () => ({ isArchived }) => (
  <div data-testid="mock-result-item">{isArchived ? "Archived result" : "Current result"}</div>
));
jest.mock("@/components/mine/Permit/Search/components/MarkdownViewer", () => () => (
  <div data-testid="mock-markdown-viewer">MarkdownViewer</div>
));
jest.mock("./NowApplicationDocumentSearchSplashScreen", () => () => (
  <div data-testid="mock-splash-screen">SplashScreen</div>
));
jest.mock("@mds/common/wrappers/AuthorizationWrapper", () => ({ children }) => <>{children}</>);
// Searches run straight away, unless a test turns on the real 300ms debounce
let mockUseRealDebounce = false;
jest.mock("lodash", () => {
  const actual = jest.requireActual("lodash");
  return {
    ...actual,
    debounce: (fn: (...args: unknown[]) => unknown, wait: number) =>
      mockUseRealDebounce ? actual.debounce(fn, wait) : Object.assign(fn, { cancel: jest.fn() }),
  };
});

const createMockStore = (preloadedState = {}) => {
  return configureStore({
    reducer: {
      nowApplicationSearch: nowApplicationSearchReducer,
    },
    preloadedState: {
      nowApplicationSearch: {
        results: null,
        loading: false,
        documentLoading: false,
        aiLoading: false,
        indexing: false,
        cancelling: false,
        indexerStatus: null,
        indexerStatusLoading: false,
        query: "",
        filters: [],
        allFacets: {},
        nowApplicationGuid: "test-guid",
        ...preloadedState,
      },
    },
  });
};

describe("NowApplicationDocumentSearch", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockAxios.get.mockResolvedValue({ data: { status: "never_run" } });
    mockAxios.post.mockResolvedValue({ data: {} });
    mockAxios.delete.mockResolvedValue({ data: {} });
  });

  it("renders splash screen initially when no query or filters exist", async () => {
    const store = createMockStore();
    render(
      <Provider store={store}>
        <NowApplicationDocumentSearch mineGuid="mine-guid" nowApplicationGuid="test-guid" />
      </Provider>
    );

    await waitFor(() => {
      expect(screen.getByTestId("mock-splash-screen")).toBeInTheDocument();
    });
  });

  it("renders main search view when query exists", async () => {
    const store = createMockStore({ query: "test" });
    render(
      <Provider store={store}>
        <NowApplicationDocumentSearch mineGuid="mine-guid" nowApplicationGuid="test-guid" />
      </Provider>
    );

    expect(screen.getByText("Application Document Search")).toBeInTheDocument();
    expect(screen.getByTestId("mock-search-box")).toBeInTheDocument();
    expect(screen.getByTestId("mock-search-results")).toBeInTheDocument();
  });

  it("renders main search view when filters exist", async () => {
    const store = createMockStore({ filters: [{ category: "Type", value: "PDF" }] });
    render(
      <Provider store={store}>
        <NowApplicationDocumentSearch mineGuid="mine-guid" nowApplicationGuid="test-guid" />
      </Provider>
    );

    expect(screen.getByText("Application Document Search")).toBeInTheDocument();
  });

  it("shows active artifact context row when artifact filters are selected", () => {
    const store = createMockStore({
      query: "table data",
      filters: [
        { category: "artifact_type", value: "table" },
        { category: "artifact_category", value: "map" },
        { category: "artifact_page_number", value: "4" },
      ],
    });

    render(
      <Provider store={store}>
        <NowApplicationDocumentSearch mineGuid="mine-guid" nowApplicationGuid="test-guid" />
      </Provider>
    );

    expect(screen.getByText("Application Document Search")).toBeInTheDocument();
    expect(screen.getByTestId("mock-search-results")).toBeInTheDocument();
  });

  it("does not show artifact context row when only non-artifact filters are selected", () => {
    const store = createMockStore({
      query: "technical report",
      filters: [{ category: "document_type", value: "Technical Report" }],
    });

    render(
      <Provider store={store}>
        <NowApplicationDocumentSearch mineGuid="mine-guid" nowApplicationGuid="test-guid" />
      </Provider>
    );

    expect(screen.queryByText("Showing results for:")).not.toBeInTheDocument();
  });

  describe("status polling", () => {
    beforeEach(() => {
      jest.useFakeTimers();
    });

    afterEach(() => {
      jest.useRealTimers();
    });

    it("keeps polling for status while indexing is running", async () => {
      mockAxios.get.mockResolvedValue({ data: { status: "running", percent: 10 } });
      const store = createMockStore({ indexerStatus: { status: "running", percent: 10 } });
      render(
        <Provider store={store}>
          <NowApplicationDocumentSearch mineGuid="mine-guid" nowApplicationGuid="test-guid" />
        </Provider>
      );

      const initialCalls = mockAxios.get.mock.calls.length;

      await act(async () => {
        jest.advanceTimersByTime(2_000);
      });

      expect(mockAxios.get.mock.calls.length).toBeGreaterThan(initialCalls);
    });

    it("stops polling once indexing has reached a terminal status", async () => {
      mockAxios.get.mockResolvedValue({ data: { status: "success", document_count: 3 } });
      const store = createMockStore({
        indexerStatus: { status: "success", document_count: 3 },
      });
      render(
        <Provider store={store}>
          <NowApplicationDocumentSearch mineGuid="mine-guid" nowApplicationGuid="test-guid" />
        </Provider>
      );

      const initialCalls = mockAxios.get.mock.calls.length;

      // Advance well past what the old idle-polling interval (10s) would have fired.
      await act(async () => {
        jest.advanceTimersByTime(30_000);
      });

      expect(mockAxios.get.mock.calls.length).toBe(initialCalls);
    });

    it.each(["success", "partial", "error", "cancelled"])(
      "updates the open drawer from starting through progress to %s, then stops polling",
      async (status) => {
        const store = createMockStore();
        render(
          <MemoryRouter>
            <Provider store={store}>
              <NowApplicationDocumentSearch mineGuid="mine-guid" nowApplicationGuid="test-guid" />
            </Provider>
          </MemoryRouter>
        );
        await act(async () => {});
        fireEvent.click(screen.getByRole("button", { name: "Indexing status: Never indexed" }));

        const runningStatus = {
          status: "running",
          run_id: "run-guid",
          items_processed: 0,
          document_count: 3,
          error_count: 0,
        };
        mockAxios.get.mockResolvedValue({ data: runningStatus });
        mockAxios.post.mockResolvedValue({ data: { run_id: "run-guid", status: "running" } });
        await act(async () => {
          fireEvent.click(screen.getByRole("button", { name: "Index documents" }));
        });

        expect(screen.getByRole("button", { name: "Indexing status: Indexing" })).toHaveAttribute(
          "aria-expanded",
          "true"
        );
        expect(screen.getByText("Progress: 0 of 3")).toBeInTheDocument();
        expect(screen.getByRole("link", { name: "View run details" })).toHaveAttribute(
          "href",
          "/admin/dashboard/mine-search/indexing/mine-guid?mine_guid=mine-guid&run_id=run-guid#indexing-runs"
        );

        const initialCalls = mockAxios.get.mock.calls.length;
        mockAxios.get.mockResolvedValue({ data: { ...runningStatus, items_processed: 1 } });
        await act(async () => {
          jest.advanceTimersByTime(2_000);
        });
        expect(mockAxios.get).toHaveBeenCalledTimes(initialCalls + 1);
        expect(screen.getByText("Progress: 1 of 3")).toBeInTheDocument();

        mockAxios.get.mockResolvedValue({
          data: { ...runningStatus, status, items_processed: 3 },
        });
        await act(async () => {
          jest.advanceTimersByTime(2_000);
        });
        expect(screen.getByText("Progress: 3 of 3")).toBeInTheDocument();
        expect(screen.queryByRole("button", { name: "Cancel indexing" })).not.toBeInTheDocument();
        expect(screen.getByRole("button", { name: "Re-index documents" })).toBeInTheDocument();
        expect(store.getState().nowApplicationSearch.indexerStatus.status).toBe(status);

        const finalCalls = mockAxios.get.mock.calls.length;
        await act(async () => {
          jest.advanceTimersByTime(10_000);
        });
        expect(mockAxios.get).toHaveBeenCalledTimes(finalCalls);
      }
    );

    it("polls the new application scope after switching applications during a run", async () => {
      mockAxios.get.mockResolvedValue({ data: { status: "running" } });
      const store = createMockStore();
      const { rerender, unmount } = render(
        <Provider store={store}>
          <NowApplicationDocumentSearch mineGuid="mine-guid" nowApplicationGuid="test-guid" />
        </Provider>
      );
      await act(async () => {});

      rerender(
        <Provider store={store}>
          <NowApplicationDocumentSearch mineGuid="other-mine" nowApplicationGuid="other-now" />
        </Provider>
      );
      await act(async () => {});
      mockAxios.get.mockClear();
      await act(async () => {
        jest.advanceTimersByTime(2_000);
      });
      expect(mockAxios.get).toHaveBeenCalledTimes(1);
      expect(mockAxios.get).toHaveBeenCalledWith(
        expect.stringContaining(
          "/mines/other-mine/search/index/status?now_application_guid=other-now"
        ),
        expect.anything()
      );

      unmount();
      mockAxios.get.mockClear();
      await act(async () => {
        jest.advanceTimersByTime(10_000);
      });
      expect(mockAxios.get).not.toHaveBeenCalled();
    });
  });

  describe("archived files filter", () => {
    const noticeOfWork = {
      documents: [{ mine_document: { document_manager_guid: "current-guid" } }],
      archived_documents: [{ mine_document: { document_manager_guid: "archived-guid" } }],
    };
    const filters = [{ category: "document_type", value: "Map" }];

    const renderSearch = (props = {}) => {
      const store = createMockStore({ query: "test", filters });
      render(
        <Provider store={store}>
          <NowApplicationDocumentSearch
            mineGuid="mine-guid"
            nowApplicationGuid="test-guid"
            noticeOfWork={noticeOfWork}
            {...props}
          />
        </Provider>
      );
    };

    let searchSpy: jest.SpyInstance;
    beforeEach(() => {
      searchSpy = jest
        .spyOn(nowApplicationSearchSlice, "searchNowApplicationDocuments")
        .mockReturnValue({ type: "mock-search" } as any);
    });
    afterEach(() => searchSpy.mockRestore());

    it("labels archived files in the results", () => {
      renderSearch();

      expect(screen.getByText("Archived result")).toBeInTheDocument();
    });

    it("only shows archived files, keeping the current search and filters", () => {
      renderSearch();

      fireEvent.click(screen.getByText("Only archived"));

      expect(searchSpy).toHaveBeenCalledWith({
        nowApplicationGuid: "test-guid",
        query: "test",
        filters,
        documentManagerGuids: ["archived-guid"],
      });
    });

    it("hides archived files by only searching the current files", () => {
      renderSearch();

      fireEvent.click(screen.getByText("Hide archived"));

      expect(searchSpy).toHaveBeenCalledWith(
        expect.objectContaining({ documentManagerGuids: ["current-guid"] })
      );
    });

    it("keeps only showing archived files when the filters change", () => {
      renderSearch();

      fireEvent.click(screen.getByText("Only archived"));
      fireEvent.click(screen.getByText("Apply filters"));

      expect(searchSpy).toHaveBeenLastCalledWith(
        expect.objectContaining({ filters: [], documentManagerGuids: ["archived-guid"] })
      );
    });

    it("searches every file again when switching back to all files", () => {
      renderSearch();

      fireEvent.click(screen.getByText("Only archived"));
      fireEvent.click(screen.getByText("All files"));

      expect(searchSpy).toHaveBeenLastCalledWith(
        expect.objectContaining({ documentManagerGuids: undefined })
      );
    });

    it("drops a typed search that was still waiting when the filter changes", () => {
      jest.useFakeTimers();
      mockUseRealDebounce = true;
      try {
        renderSearch();

        fireEvent.click(screen.getByText("Type a search"));
        fireEvent.click(screen.getByText("Only archived"));
        act(() => {
          jest.advanceTimersByTime(300);
        });

        expect(searchSpy).toHaveBeenCalledTimes(1);
        expect(searchSpy).toHaveBeenCalledWith(
          expect.objectContaining({ documentManagerGuids: ["archived-guid"] })
        );
      } finally {
        mockUseRealDebounce = false;
        jest.useRealTimers();
      }
    });

    it("isn't shown when the application has no archived files", () => {
      renderSearch({ noticeOfWork: { ...noticeOfWork, archived_documents: [] } });

      expect(screen.queryByText("Only archived")).not.toBeInTheDocument();
      expect(screen.getByText("Current result")).toBeInTheDocument();
    });
  });
});
