import React from "react";
import { MemoryRouter } from "react-router-dom";
import { render } from "@testing-library/react";
import { ReduxWrapper } from "@/tests/utils/ReduxWrapper";
import { shallowRender } from "@mds/common/tests/utils/shallowRender";
import { ContactHomePage } from "@/components/dashboard/contactsHomePage/ContactHomePage";
import * as MOCK from "@mds/common/tests/mocks/dataMocks";

const dispatchProps = {
  fetchParties: jest.fn(() => Promise.resolve({})),
  fetchProvinceCodes: jest.fn(),
  fetchPartyRelationshipTypes: jest.fn(() => Promise.resolve({})),
  openModal: jest.fn(),
  closeModal: jest.fn(),
};
const reducerProps = {
  location: { search: " " },
  history: {
    replace: jest.fn(),
    location: {},
  },
  parties: MOCK.PARTY.parties,
  provinceOptions: MOCK.DROPDOWN_PROVINCE_OPTIONS,
  pageData: MOCK.PAGE_DATA,
  partyRelationshipTypesList: MOCK.PARTY_RELATIONSHIP_TYPES,
  relationshipTypeHash: MOCK.PARTY_RELATIONSHIP_TYPE_HASH,
};

// TypeError: Cannot read properties of undefined (reading 'length')

//     80 |     phone: party.phone_no && party.phone_no !== "Unknown" ? party.phone_no : Strings.EMPTY_FIELD,
//     81 |     role:
//   > 82 |       party.mine_party_appt.length > 0
describe("ContactHomePage", () => {
  it("renders properly", () => {
    const component = shallowRender(<ContactHomePage {...dispatchProps} {...reducerProps} />);
    expect(component).toMatchSnapshot();
  });

  describe("componentDidMount", () => {
    const renderWithSearch = (search: string) => {
      const history = { replace: jest.fn(), location: {} };
      render(
        <MemoryRouter>
          <ReduxWrapper>
            <ContactHomePage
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

    it("replaces the URL with the default params when it has none", () => {
      const history = renderWithSearch("");

      expect(history.replace).toHaveBeenCalledWith(
        "/dashboard/contacts/?page=1&per_page=10&type=PER&relationships=mine_party_appt"
      );
    });

    it("keeps the params from the URL", () => {
      const history = renderWithSearch("?page=2&per_page=25");

      expect(history.replace).toHaveBeenCalledWith(
        "/dashboard/contacts/?page=2&per_page=25&type=PER&relationships=mine_party_appt"
      );
    });
  });
});
