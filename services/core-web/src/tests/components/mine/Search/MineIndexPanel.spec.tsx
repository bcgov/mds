import React from "react";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { Provider } from "react-redux";
import { MemoryRouter, useLocation } from "react-router-dom";
import { getStore } from "@mds/common/redux/rootState";
import * as ActionTypes from "@mds/common/constants/actionTypes";
import { USER_ROLES } from "@mds/common/constants/environment";
import { MineIndexSource } from "@mds/common/interfaces/search/mine-search.interface";
import { clearMineSearch } from "@mds/common/redux/slices/mineSearchSlice";
import MineIndexPanel from "@/components/mine/Search/MineIndexPanel";

jest.mock("@mds/common/redux/customAxios", () => ({
  __esModule: true,
  default: () => ({
    get: jest.fn((url: string) =>
      Promise.resolve({
        data: url.includes("/sources")
          ? [
              {
                source_type: "now_application",
                label: "Notice of Work application documents",
                kind: "document",
                count: 2,
                last_indexed: "2026-12-15T12:00:00Z",
                records_as_of: null,
                status: "success",
              },
            ]
          : { status: "running" },
      })
    ),
    post: jest.fn().mockResolvedValue({ data: { run_id: "run-id", status: "running" } }),
    delete: jest.fn().mockResolvedValue({ data: { status: "cancelled" } }),
  }),
}));

const source: MineIndexSource = {
  source_type: "now_application",
  label: "Notice of Work application documents",
  kind: "document",
  count: 2,
  last_indexed: "2026-12-15T12:00:00Z",
  records_as_of: null,
  status: "success",
};

const LocationProbe = () => {
  const location = useLocation();
  return <span data-testid="current-path">{location.pathname}</span>;
};

const renderPanel = (isAdmin = true) => {
  const store = getStore();
  act(() => {
    if (isAdmin) {
      store.dispatch({
        type: ActionTypes.STORE_USER_ACCESS_DATA,
        payload: { roles: [USER_ROLES.role_admin] },
      });
    }
    store.dispatch(clearMineSearch("mine-guid"));
    store.dispatch({
      type: "mineSearch/fetchMineIndexSources/fulfilled",
      payload: [source],
      meta: { arg: "mine-guid", requestId: "sources-request" },
    });
    store.dispatch({
      type: "mineSearch/fetchMineIndexStatus/fulfilled",
      payload: { status: "never_run" },
      meta: { arg: "mine-guid", requestId: "status-request" },
    });
  });
  return {
    store,
    ...render(
      <Provider store={store}>
        <MemoryRouter>
          <MineIndexPanel mineGuid="mine-guid" />
          <LocationProbe />
        </MemoryRouter>
      </Provider>
    ),
  };
};

describe("MineIndexPanel", () => {
  it("shows freshness details and sends document selection to the admin wizard", () => {
    renderPanel();
    fireEvent.click(screen.getByRole("button", { name: "Indexing status: Never indexed" }));

    expect(screen.getByText("Records live as of: Not available")).toBeInTheDocument();
    expect(screen.getByText(/Documents last synced: .+2026/)).toBeInTheDocument();

    expect(screen.getByText("Mine documents have not been indexed yet.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Index documents" }));
    expect(screen.getByTestId("current-path")).toHaveTextContent(
      "/admin/dashboard/mine-search/indexing/mine-guid"
    );
  });

  it("hides indexing actions from non-admin users", () => {
    renderPanel(false);
    fireEvent.click(screen.getByRole("button", { name: "Indexing status: Never indexed" }));

    expect(screen.queryByRole("button", { name: "Index documents" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Bulk indexing" })).not.toBeInTheDocument();
  });

  it("shows a partial status and warning when some documents fail", () => {
    const { store } = renderPanel();
    fireEvent.click(screen.getByRole("button", { name: "Indexing status: Never indexed" }));

    act(() => {
      store.dispatch({
        type: "mineSearch/fetchMineIndexStatus/fulfilled",
        payload: {
          status: "partial",
          error_count: 1,
          error_message: "1 document could not be downloaded.",
          run_id: "run-guid",
          last_run_end: "2026-12-21T12:00:00Z",
        },
        meta: { arg: "mine-guid", requestId: "partial-status-request" },
      });
    });

    expect(
      screen.getByText("The last indexing run completed with some errors.")
    ).toBeInTheDocument();
    expect(screen.getByText("1 document failed.")).toBeInTheDocument();
    expect(screen.queryByText("1 document could not be downloaded.")).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "View run results" })).toHaveAttribute(
      "href",
      "/admin/dashboard/mine-search/indexing/mine-guid?mine_guid=mine-guid&run_id=run-guid#indexing-runs"
    );
  });
});
