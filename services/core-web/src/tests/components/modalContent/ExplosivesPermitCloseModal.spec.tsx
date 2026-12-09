import React from "react";
import { shallowRender } from "@/tests/utils/shallowRender";
import { ExplosivesPermitCloseModal } from "@/components/modalContent/ExplosivesPermitCloseModal";

const props = {
  onSubmit: jest.fn(),
  closeModal: jest.fn(),
};

describe("ExplosivesPermitCloseModal", () => {
  it("renders properly", () => {
    const component = shallowRender(<ExplosivesPermitCloseModal {...props} />);
    expect(component).toMatchSnapshot();
  });
});
