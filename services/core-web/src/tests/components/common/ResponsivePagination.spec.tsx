import React from "react";
import { shallowRender } from "@mds/common/tests/utils/shallowRender";
import ResponsivePagination from "@mds/common/components/common/ResponsivePagination";

const props = {
  currentPage: 1,
  pageTotal: 1000,
  itemsPerPage: 25,
};
const dispatchProps = {
  onPageChange: jest.fn(),
};

describe("ResponsivePagination", () => {
  it("renders properly", () => {
    const wrapper = shallowRender(<ResponsivePagination {...props} {...dispatchProps} />);
    expect(wrapper).toMatchSnapshot();
  });
});
