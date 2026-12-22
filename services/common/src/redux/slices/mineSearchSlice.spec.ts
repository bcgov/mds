import { getStore } from "@mds/common/redux/rootState";
import {
  searchMine,
  selectMineSearchResults,
  selectMineDocumentLoading,
  selectMineAiLoading,
} from "@mds/common/redux/slices/mineSearchSlice";
import { createEventSource } from "eventsource-client";

jest.mock("eventsource-client", () => ({
  createEventSource: jest.fn(),
}));

describe("mineSearchSlice", () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it("sends a scoped query and stores document, answer, and citation events", async () => {
    const store = getStore();
    let options: any;
    (createEventSource as jest.Mock).mockImplementation((eventSourceOptions) => {
      options = eventSourceOptions;
      return { close: jest.fn() };
    });

    await store.dispatch(searchMine({ mineGuid: "mine-guid", query: "permit" }));

    expect(options.url).toContain("/mines/mine-guid/search");
    expect(JSON.parse(options.body)).toEqual({ query: "permit" });

    options.onMessage({
      event: "documents",
      data: JSON.stringify({
        documents: [
          {
            id: "document-1",
            content: "mine evidence",
            meta: { mine_guid: "mine-guid", source_type: "report" },
            score: 0.9,
          },
        ],
      }),
    });
    options.onMessage({
      event: "prompt",
      data: JSON.stringify({
        answer_markdown: "An answer [1].",
        source_counts: { report: 1 },
        citations: [{ n: 1, mine_guid: "mine-guid" }],
      }),
    });

    expect(selectMineSearchResults(store.getState())).toEqual({
      documents: [
        {
          id: "document-1",
          content: "mine evidence",
          meta: { mine_guid: "mine-guid", source_type: "report" },
          score: 0.9,
        },
      ],
      facets: undefined,
      prompt: {
        answer_markdown: "An answer [1].",
        source_counts: { report: 1 },
        citations: [{ n: 1, mine_guid: "mine-guid" }],
      },
    });
    expect(selectMineDocumentLoading(store.getState())).toBe(false);
    expect(selectMineAiLoading(store.getState())).toBe(true);
  });

  it("ignores stream events after the user switches to another mine", async () => {
    const store = getStore();
    let options: any;
    (createEventSource as jest.Mock).mockImplementation((eventSourceOptions) => {
      options = eventSourceOptions;
      return { close: jest.fn() };
    });

    await store.dispatch(searchMine({ mineGuid: "first-mine", query: "permit" }));
    store.dispatch({ type: "mineSearch/clearMineSearch", payload: "second-mine" });
    options.onMessage({
      event: "documents",
      data: JSON.stringify({ documents: [], facets: [] }),
    });

    expect(selectMineSearchResults(store.getState())).toBeNull();
  });
});
