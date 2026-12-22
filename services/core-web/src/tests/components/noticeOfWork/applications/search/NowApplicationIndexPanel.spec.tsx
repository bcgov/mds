import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ENVIRONMENT } from "@mds/common/constants/environment";
import * as API from "@mds/common/constants/API";
import NowApplicationIndexPanel from "@/components/noticeOfWork/applications/search/NowApplicationIndexPanel";
import { ReduxWrapper } from "@/tests/utils/ReduxWrapper";

const mockPost = jest.fn().mockResolvedValue({});

jest.mock("@mds/common/redux/customAxios", () => ({
  __esModule: true,
  default: jest.fn(() => ({ post: mockPost })),
}));

describe("NowApplicationIndexPanel", () => {
  beforeEach(() => mockPost.mockClear());

  it("opens application-specific status and indexes only that application", async () => {
    render(
      <ReduxWrapper
        initialState={{
          nowApplicationSearch: {
            indexerStatus: null,
            indexing: false,
            cancelling: false,
          },
        }}
      >
        <NowApplicationIndexPanel mineGuid="mine-guid" nowApplicationGuid="now-guid" />
      </ReduxWrapper>
    );

    fireEvent.click(screen.getByRole("button", { name: "Indexing status: Never indexed" }));
    expect(
      screen.getByText(
        "Indexing is limited to documents attached to this Notice of Work application."
      )
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Index documents" }));

    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith(
        `${ENVIRONMENT.apiUrl}${API.MINE_SEARCH_INDEX("mine-guid")}`,
        { source_types: ["now_application"], mode: "full", now_application_guid: "now-guid" },
        expect.anything()
      );
    });
  });
});
