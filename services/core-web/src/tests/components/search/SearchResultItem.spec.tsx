import React from "react";
import { MemoryRouter } from "react-router-dom";
import { render, screen, fireEvent } from "@testing-library/react";
import { shallowRender } from "@mds/common/tests/utils/shallowRender";
import { SearchResultItem } from "@/components/search/GlobalSearch/components/SearchResultItem";

const mockOnClick = jest.fn();
const mockOnMouseEnter = jest.fn();

const defaultProps = {
  index: 0,
  selectedIndex: -1,
  searchTerm: "test",
  onClick: mockOnClick,
  onMouseEnter: mockOnMouseEnter,
};

const mineResult = {
  type: "mine",
  score: 1.0,
  result: {
    id: "mine-guid-1",
    value: "Test Mine",
    description: "Mine #: M-001",
    highlight: null,
    mine_guid: "mine-guid-1",
    mines: null,
  },
};

const singleMinePermit = {
  type: "permit",
  score: 1.0,
  result: {
    id: "permit-guid-1",
    value: "CX-123",
    description: "Jane Smith | Status: APP",
    highlight: null,
    mine_guid: "mine-guid-1",
    mines: [{ mine_guid: "mine-guid-1", mine_name: "Mine One" }],
  },
};

const multiMinePermit = {
  type: "permit",
  score: 1.0,
  result: {
    id: "permit-guid-2",
    value: "CX-456",
    description: "John Doe | Status: APP",
    highlight: null,
    mine_guid: "mine-guid-1",
    mines: [
      { mine_guid: "mine-guid-1", mine_name: "Mine One" },
      { mine_guid: "mine-guid-2", mine_name: "Mine Two" },
    ],
  },
};

const renderItem = (item, props = {}) =>
  render(
    <MemoryRouter>
      <SearchResultItem item={item as any} {...defaultProps} {...props} />
    </MemoryRouter>
  );

describe("SearchResultItem", () => {
  it("renders properly for a non-permit result", () => {
    const component = shallowRender(<SearchResultItem item={mineResult as any} {...defaultProps} />);
    expect(component).toMatchSnapshot();
  });

  it("does not show multi-mine indicator for a single-mine permit", () => {
    renderItem(singleMinePermit);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("shows multi-mine indicator for a permit with multiple mines", () => {
    renderItem(multiMinePermit);
    expect(screen.getAllByRole("button")).toHaveLength(1);
    expect(screen.getByRole("button")).toHaveTextContent("Associated with 2 Mines");
  });

  it("renders a popover with a link per mine for multi-mine permits", async () => {
    renderItem(multiMinePermit);
    fireEvent.click(screen.getByRole("button"));
    expect(await screen.findByRole("link", { name: "Mine One" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Mine Two" })).toBeInTheDocument();
  });

  it("does not trigger the item click when the mine indicator button is clicked", () => {
    renderItem(multiMinePermit);
    fireEvent.click(screen.getByRole("button"));
    expect(mockOnClick).not.toHaveBeenCalled();
  });
});
