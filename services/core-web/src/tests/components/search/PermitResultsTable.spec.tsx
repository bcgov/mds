import React from "react";
import { MemoryRouter } from "react-router-dom";
import { render, screen } from "@testing-library/react";
import { shallowRender } from "@mds/common/tests/utils/shallowRender";
import { ReduxWrapper } from "@/tests/utils/ReduxWrapper";
import { PermitResultsTable } from "@/components/search/PermitResultsTable";
import * as MOCK from "@mds/common/tests/mocks/dataMocks";

const multiMinePermitMock = {
  permit_guid: "...",
  permit_no: "CX-123",
  mine: [
    { mine_guid: "abc", mine_name: "Mine One", mine_no: "M-001" },
    { mine_guid: "def", mine_name: "Mine Two", mine_no: "M-002" },
  ]
}

const reducerProps = {
  header: MOCK.SEARCH_OPTIONS[2].description,
  highlightRegex: RegExp(".*"),
  searchResults: MOCK.PERMIT_SEARCH_RESULTS,
};

describe("PermitResultsTable", () => {
  it("renders properly", () => {
    const component = shallowRender(<PermitResultsTable {...reducerProps} />);
    expect(component).toMatchSnapshot();
  });

  it("renders comma-separated mine links for multi-mine permits", () => {
    render(
      <MemoryRouter>
        <ReduxWrapper>
          <PermitResultsTable
            header="Permits"
            highlightRegex={RegExp(".*")}
            searchResults={[multiMinePermitMock]}
          />
        </ReduxWrapper>
      </MemoryRouter>
    );
    // There should be 2 links (1 for each associated mine) in the Mine(s) column
    const mineOne = screen.getByRole("link", { name: /Mine One/ });
    const mineTwo = screen.getByRole("link", { name: /Mine Two/ });
    expect(mineOne).toBeInTheDocument();
    expect(mineTwo).toBeInTheDocument();
    expect(mineOne.getAttribute("href")).not.toEqual(mineTwo.getAttribute("href"));
  });
});
