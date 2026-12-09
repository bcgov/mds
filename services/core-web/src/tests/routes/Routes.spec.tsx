import React from "react";
import { shallowRender } from "@/tests/utils/shallowRender";
import Routes from "@/routes/Routes";

const props = {};

describe("Routes ", () => {
  it("renders properly", () => {
    const component = shallowRender(<Routes {...props} />);
    expect(component).toMatchSnapshot();
  });
});
