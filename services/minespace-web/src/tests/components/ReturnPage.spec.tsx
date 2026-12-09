import React from "react";
import { shallowRender } from "@/tests/utils/shallowRender";
import { ReturnPage } from "@/components/pages/ReturnPage";

const props = {
  location: { search: "type=login&code=blah" },
  redirect: "/",
};
const dispatchProps = {
  unAuthenticateUser: jest.fn(),
  authenticateUser: jest.fn(),
};

describe("ReturnPage", () => {
  // TODO: FIX SSO MIGRATION TEST
  it.skip("renders properly", () => {
    const component = shallowRender(<ReturnPage />);
    expect(component).toMatchSnapshot();
  });
});
