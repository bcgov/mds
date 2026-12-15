import React from "react";
import { shallowRender } from "@mds/common/tests/utils/shallowRender";
import * as String from "@mds/common/constants/strings";
import RedirectRoute from "@/routes/routeWrappers/RedirectRoute";
import * as routes from "@/constants/routes";

const props = {
  path: routes.DASHBOARD.route,
  redirectTo: routes.MINE_HOME_PAGE.dynamicRoute({
    page: String.DEFAULT_PAGE,
    per_page: String.DEFAULT_PER_PAGE,
  }),
};

describe("RedirectRoute ", () => {
  it("renders properly", () => {
    const component = shallowRender(<RedirectRoute {...props} />);
    expect(component).toMatchSnapshot();
  });
});
