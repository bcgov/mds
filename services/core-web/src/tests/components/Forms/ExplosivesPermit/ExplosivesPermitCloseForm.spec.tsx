import React from "react";
import { shallowRender } from "@mds/common/tests/utils/shallowRender";
import { ExplosivesPermitCloseForm } from "@/components/Forms/ExplosivesPermit/ExplosivesPermitCloseForm";

const props = {
  submitting: false,
  title: "Close Permit",
  onSubmit: jest.fn(),
  closeModal: jest.fn(),
};

describe("ExplosivesPermitCloseForm", () => {
  it("renders properly", () => {
    const component = shallowRender(<ExplosivesPermitCloseForm {...props} />);
    expect(component).toMatchSnapshot();
  });
});
