import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { configureStore } from "@reduxjs/toolkit";
import { Provider } from "react-redux";
import customAxios from "@mds/common/redux/customAxios";
import nowApplicationSearchReducer from "@mds/common/redux/slices/nowApplicationSearchSlice";
import NowApplicationDocumentSearch from "./NowApplicationDocumentSearch";

jest.mock("@mds/common/redux/customAxios", () => {
  const mockAxios = {
    get: jest.fn(),
    post: jest.fn(),
    delete: jest.fn(),
  };
  return jest.fn(() => mockAxios);
});

const mockAxios = customAxios() as jest.Mocked<any>;

const createStore = (indexerStatus = null) =>
  configureStore({
    reducer: { nowApplicationSearch: nowApplicationSearchReducer },
    preloadedState: {
      nowApplicationSearch: {
        results: null,
        loading: false,
        documentLoading: false,
        aiLoading: false,
        indexing: false,
        cancelling: false,
        indexerStatus,
        indexerStatusLoading: false,
        query: "",
        filters: [],
        allFacets: {},
        nowApplicationGuid: "now-guid",
      },
    },
  });

describe("Notice of Work indexing compatibility", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockAxios.get.mockResolvedValue({ data: { status: "never_run" } });
    mockAxios.post.mockResolvedValue({ data: {} });
    mockAxios.delete.mockResolvedValue({ data: {} });
  });

  it("starts indexing through the retained NoW endpoint after opening the shared drawer", async () => {
    render(
      <Provider store={createStore()}>
        <NowApplicationDocumentSearch nowApplicationGuid="now-guid" />
      </Provider>
    );

    const statusButton = await screen.findByRole("button", {
      name: "Indexing status: Never indexed",
    });
    fireEvent.click(statusButton);
    fireEvent.click(screen.getByRole("button", { name: /Index Documents/ }));

    await waitFor(() => {
      expect(mockAxios.post).toHaveBeenCalledWith(
        expect.stringContaining("/now-applications/now-guid/document-search/index"),
        {},
        expect.anything()
      );
    });
  });

  it("continues to present the legacy transient-failure status as a warning", () => {
    render(
      <Provider store={createStore({ status: "transientFailure", error_count: 1 } as any)}>
        <NowApplicationDocumentSearch nowApplicationGuid="now-guid" />
      </Provider>
    );

    expect(
      screen.getByRole("button", { name: "Indexing status: Index warning" })
    ).toBeInTheDocument();
  });
});
