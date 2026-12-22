import React from "react";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { Provider } from "react-redux";
import { MemoryRouter, Route } from "react-router-dom";
import { getStore } from "@mds/common/redux/rootState";
import {
  setMineQuery,
  setMineSearchError,
  updateMinePromptResults,
  updateMineSearchResults,
} from "@mds/common/redux/slices/mineSearchSlice";
import MineSearch from "@/components/mine/Search/MineSearch";

jest.mock("@mds/common/redux/customAxios", () => ({
  __esModule: true,
  default: () => ({
    get: jest.fn((url: string) =>
      Promise.resolve({
        data: url.includes("/sources") ? [] : { status: "never_run" },
      })
    ),
  }),
}));

const renderMineSearch = () => {
  const store = getStore();
  const view = render(
    <Provider store={store}>
      <MemoryRouter initialEntries={["/mine-dashboard/mine-guid/search"]}>
        <Route path="/mine-dashboard/:id/search">
          <MineSearch />
        </Route>
      </MemoryRouter>
    </Provider>
  );
  return { ...view, store };
};

describe("MineSearch", () => {
  it("shows a mine-specific title and search placeholder on the splash screen", () => {
    renderMineSearch();

    expect(screen.getByRole("heading", { name: /Search this mine/ })).toBeInTheDocument();
    expect(screen.getAllByPlaceholderText("Search mine records and documents...")).toHaveLength(1);
  });

  it("announces an empty search result state", () => {
    const { store } = renderMineSearch();
    act(() => {
      store.dispatch(setMineQuery("permit"));
      store.dispatch(
        updateMineSearchResults({
          documents: [],
          facets: { source_type: [] },
        })
      );
    });

    expect(screen.getByRole("status")).toHaveTextContent(
      "No results found. Try broader search terms."
    );
    expect(
      screen.getByText("Documents may need indexing before they appear in search.")
    ).toBeInTheDocument();
  });

  it("shows a visible search error", () => {
    const { store } = renderMineSearch();
    act(() => {
      store.dispatch(setMineQuery("permit"));
      store.dispatch(setMineSearchError("Search is temporarily unavailable."));
    });

    expect(screen.getByRole("alert")).toHaveTextContent("Search is temporarily unavailable.");
    expect(screen.getByRole("status")).toHaveTextContent("Search is temporarily unavailable.");
  });

  it("announces indexing-in-progress and never-indexed states", () => {
    const { store } = renderMineSearch();
    act(() => {
      store.dispatch({
        type: "mineSearch/fetchMineIndexStatus/fulfilled",
        payload: { status: "running" },
        meta: { arg: "mine-guid", requestId: "running-status" },
      });
    });
    fireEvent.click(screen.getByRole("button", { name: "Indexing status: Indexing" }));
    expect(screen.getByText("Results may be incomplete while indexing.")).toBeInTheDocument();

    act(() => {
      store.dispatch({
        type: "mineSearch/fetchMineIndexStatus/fulfilled",
        payload: { status: "never_run" },
        meta: { arg: "mine-guid", requestId: "never-status" },
      });
    });
    expect(screen.getByText("Mine documents have not been indexed yet.")).toBeInTheDocument();
  });

  it("filters source results by type and shows answer counts and disclaimer", () => {
    const { store } = renderMineSearch();
    act(() => {
      store.dispatch(setMineQuery("permit"));
      store.dispatch(
        updateMineSearchResults({
          documents: [
            {
              id: "permit-1",
              content: "Permit evidence",
              meta: { mine_guid: "mine-guid", source_type: "permit", source_number: 1 },
              score: 0.9,
            },
            {
              id: "report-1",
              content: "Report evidence",
              meta: { mine_guid: "mine-guid", source_type: "report", source_number: 2 },
              score: 0.8,
            },
          ],
          facets: {
            source_type: [
              { value: "permit", count: 1 },
              { value: "report", count: 1 },
            ],
          },
        })
      );
      store.dispatch(
        updateMinePromptResults({
          answer_markdown: "Evidence supports this answer.",
          source_counts: { permit: 1, report: 1 },
          citations: [],
        })
      );
    });

    expect(
      screen.getByText(
        (_, el) => el?.classList.contains("ant-typography") && el.textContent === "Permit evidence"
      )
    ).toBeInTheDocument();
    expect(screen.getByText("Report evidence")).toBeInTheDocument();
    expect(screen.getByText("Based on 2 sources (0 documents, 2 records)")).toBeInTheDocument();
    expect(screen.getByText(/AI-generated from indexed mine records/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "permit (1)" }));

    expect(
      screen.getByText(
        (_, el) => el?.classList.contains("ant-typography") && el.textContent === "Permit evidence"
      )
    ).toBeInTheDocument();
    expect(screen.queryByText("Report evidence")).not.toBeInTheDocument();
  });
});
