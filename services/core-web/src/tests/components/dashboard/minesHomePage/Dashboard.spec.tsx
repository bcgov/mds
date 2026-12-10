import React from "react";
import { MemoryRouter } from "react-router-dom";
import { render } from "@testing-library/react";
import { ReduxWrapper } from "@/tests/utils/ReduxWrapper";
import { shallowRender } from "@mds/common/tests/utils/shallowRender";
import { Dashboard } from "@/components/dashboard/minesHomePage/Dashboard";
import * as MOCK from "@mds/common/tests/mocks/dataMocks";

const dispatchProps = {
  fetchMineRecords: jest.fn(() => Promise.resolve({})),
  createMineRecord: jest.fn(),
  fetchStatusOptions: jest.fn(),
  fetchRegionOptions: jest.fn(),
  fetchMineDisturbanceOptions: jest.fn(),
  fetchMineTenureTypes: jest.fn(),
  fetchMineCommodityOptions: jest.fn(),
  openModal: jest.fn(),
  closeModal: jest.fn(),
  fetchPartyRelationshipTypes: jest.fn(),
  fetchPermitStatusOptions: jest.fn(),
  fetchApplicationStatusOptions: jest.fn(),
  fetchMineReportStatusOptions: jest.fn(),
};
const reducerProps = {
  location: { search: " " },
  history: {
    push: jest.fn(),
    location: {},
  },
  mines: MOCK.MINES.mines,
  mineIds: MOCK.MINES.mineIds,
  pageData: MOCK.PAGE_DATA,
  mineStatusOptions: MOCK.STATUS_OPTIONS.records,
  mineRegionOptions: MOCK.REGION_DROPDOWN_OPTIONS,
  mineDisturbanceOptions: MOCK.DISTURBANCE_OPTIONS,
  mineRegionHash: MOCK.REGION_HASH,
  mineTenureTypes: MOCK.TENURE_TYPES_DROPDOWN_OPTIONS,
  mineTenureHash: MOCK.TENURE_HASH,
};

// TypeError: component.instance is not a function
//  TypeError: component.update is not a function
describe("Dashboard", () => {
  it("renders properly", () => {
    const component = shallowRender(<Dashboard {...dispatchProps} {...reducerProps} />);
    expect(component).toMatchSnapshot();
  });

  describe("componentDidMount", () => {
    const renderWithSearch = (search: string) => {
      const history = { push: jest.fn(), location: {} };
      render(
        <MemoryRouter>
          <ReduxWrapper>
            <Dashboard
              {...dispatchProps}
              {...reducerProps}
              location={{ search }}
              history={history}
            />
          </ReduxWrapper>
        </MemoryRouter>
      );
      return history;
    };

    it("pushes the default list route when the URL has no params", () => {
      const history = renderWithSearch("");

      expect(history.push).toHaveBeenCalledWith(
        "/dashboard/mines/?page=1&per_page=10"
      );
    });

    it("keeps the list params from the URL", () => {
      const history = renderWithSearch("?page=2&per_page=25");

      expect(history.push).toHaveBeenCalledWith(
        "/dashboard/mines/?page=2&per_page=25"
      );
    });

    it("keeps the map params from the URL", () => {
      const history = renderWithSearch("?map=true&lat=49.5&long=-123.5");

      expect(history.push).toHaveBeenCalledWith(
        "/dashboard/mines?map=true&lat=49.5&long=-123.5"
      );
    });
  });
});
