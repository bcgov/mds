import React from "react";
import { shallowRender } from "@mds/common/tests/utils/shallowRender";
import DashboardRoutes from "@/routes/DashboardRoutes";

// authClient has not been assigned to ReactKeycloakProvider

//       31 |    */
//       32 |   const authenticationGuard = (props) => {
//     > 33 |     const { keycloak, initialized } = useKeycloak();
//          |                                                  ^
//       34 |
//       35 |     const authenticate = () => {
//       36 |       if (!keycloak.authenticated) {
describe("DashboardRoutes ", () => {
  it("renders properly", () => {
    const component = shallowRender(<DashboardRoutes />);
    expect(component).toMatchSnapshot();
  });
});
