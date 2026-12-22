import React from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route } from "react-router-dom";
import MineSearchBulk from "@/components/mine/Search/MineSearchBulk";

const mockGet = jest.fn();
const mockPost = jest.fn();
const mockDelete = jest.fn();

jest.mock("@mds/common/redux/customAxios", () => ({
  __esModule: true,
  default: () => ({ get: mockGet, post: mockPost, delete: mockDelete }),
}));

const mine = {
  mine_guid: "3978b722-0416-4f3d-b8c1-f587f77a90e3",
  mine_no: "123",
  mine_name: "Alpha Mine",
  region: "NW",
  major_mine_ind: true,
};

const failedRun = {
  run_id: "run-id",
  mine_guid: mine.mine_guid,
  bulk_batch_id: null,
  status: "error",
  source_types: ["mine_document"],
  mode: "full",
  document_count: 2,
  record_count: 0,
  items_processed: 1,
  error_count: 1,
  error_message: "One document failed",
  last_run_start: null,
  last_run_end: null,
};

const renderPage = (mineGuid?: string, search = "") =>
  render(
    <MemoryRouter
      initialEntries={[
        `${
          mineGuid
            ? `/admin/dashboard/mine-search/indexing/${mineGuid}`
            : "/admin/dashboard/mine-search/indexing"
        }${search}`,
      ]}
    >
      <Route path="/admin/dashboard/mine-search/indexing/:id?">
        <MineSearchBulk />
      </Route>
    </MemoryRouter>
  );

const defaultGet = (url: string) => {
  if (url.includes("mine-picker")) {
    return Promise.resolve({ data: { mines: [mine], total: 1, page: 1, per_page: 10 } });
  }
  if (url.includes("/sources")) {
    return Promise.resolve({
      data: [
        {
          source_type: "now_application",
          label: "Notice of Work",
          kind: "document",
          count: 1,
          last_indexed: null,
          records_as_of: null,
          status: "never_run",
        },
      ],
    });
  }
  return Promise.resolve({ data: { runs: [], total: 0, page: 1, per_page: 10 } });
};

describe("MineSearchBulk", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockGet.mockImplementation(defaultGet);
    mockPost.mockResolvedValue({
      data: {
        mines: [{ mine_guid: mine.mine_guid, doc_count: 2, record_count: 3 }],
        totals: { doc_count: 2, record_count: 3 },
        cost_estimate: { available: false, reason: "Rates unavailable" },
      },
    });
  });

  it("selects mines, previews counts, and explains that cost estimates are unavailable", async () => {
    renderPage();

    const mineRow = await screen.findByText("Alpha Mine");
    fireEvent.click(within(mineRow.closest("tr") as HTMLElement).getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: "Choose documents" }));
    await screen.findByLabelText("Changed only");
    expect(await screen.findByText("Notice of Work")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Dry run" }));

    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith(
        expect.stringContaining("/mines/search/index/bulk"),
        expect.objectContaining({
          mine_guids: [mine.mine_guid],
          source_types: ["now_application"],
          mode: "changed",
          dry_run: true,
        }),
        expect.anything()
      );
    });
    expect(
      await screen.findByText(
        /Cost estimates are not available until search cost rates are configured/
      )
    ).toBeInTheDocument();
  });

  it("preselects and loads the mine passed from its mine page", async () => {
    renderPage(mine.mine_guid);

    expect(await screen.findByText("Choose documents to index")).toBeInTheDocument();
    expect(await screen.findByText("1 mine selected")).toBeInTheDocument();
    expect(await screen.findByText("Notice of Work")).toBeInTheDocument();
    expect(mockGet).toHaveBeenCalledWith(
      expect.stringContaining(`mine-picker?page=1&per_page=10&mine_guid=${mine.mine_guid}`),
      expect.anything()
    );
  });

  it("filters by the linked mine and opens the linked run", async () => {
    mockGet.mockImplementation((url: string) => {
      if (url.includes("/runs/run-id")) {
        return Promise.resolve({ data: { documents: null } });
      }
      if (url.includes("/runs?")) {
        return Promise.resolve({ data: { runs: [failedRun], total: 1 } });
      }
      return defaultGet(url);
    });

    renderPage(undefined, `?mine_guid=${mine.mine_guid}&run_id=${failedRun.run_id}#indexing-runs`);

    expect(await screen.findByText("This mine only")).toBeInTheDocument();
    expect(await screen.findByText(/Document details were not recorded/)).toBeInTheDocument();
    expect(mockGet).toHaveBeenCalledWith(
      expect.stringContaining(`/runs?page=1&per_page=10&mine_guid=${mine.mine_guid}`),
      expect.anything()
    );
  });

  it("lists individual document outcomes when a run is expanded", async () => {
    mockGet.mockImplementation((url: string) => {
      if (url.includes("/runs/run-id")) {
        return Promise.resolve({
          data: {
            documents: [
              {
                item_key: "mine_document:good",
                document_manager_guid: "good",
                document_name: "indexed.pdf",
                source_type: "mine_document",
                status: "success",
                error_message: null,
              },
              {
                item_key: "mine_document:missing",
                document_manager_guid: "missing",
                document_name: "missing.pdf",
                source_type: "mine_document",
                status: "error",
                error_message: "404 Not Found",
              },
            ],
          },
        });
      }
      if (url.includes("/runs?")) {
        return Promise.resolve({ data: { runs: [failedRun], total: 1 } });
      }
      return defaultGet(url);
    });
    renderPage();
    fireEvent.click(await screen.findByRole("button", { name: "Expand row" }));
    const indexed = await screen.findByText("indexed.pdf");
    expect(within(indexed.closest("tr") as HTMLElement).getByText("Indexed")).toBeInTheDocument();
    const missing = screen.getByText("missing.pdf");
    expect(within(missing.closest("tr") as HTMLElement).getByText("Failed")).toBeInTheDocument();
    expect(screen.getByText("404 Not Found")).toBeInTheDocument();
  });

  it("does not invent document outcomes for older runs", async () => {
    mockGet.mockImplementation((url: string) => {
      if (url.includes("/runs/run-id")) {
        return Promise.resolve({ data: { documents: null } });
      }
      if (url.includes("/runs?")) {
        return Promise.resolve({ data: { runs: [failedRun], total: 1 } });
      }
      return defaultGet(url);
    });
    renderPage();
    fireEvent.click(await screen.findByRole("button", { name: "Expand row" }));
    expect(await screen.findByText(/Document details were not recorded/)).toBeInTheDocument();
    expect(screen.queryByText("Indexed")).not.toBeInTheDocument();
  });
});
