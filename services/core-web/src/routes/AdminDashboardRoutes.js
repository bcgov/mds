import React from "react";
import { Route, Switch } from "react-router-dom";
import * as routes from "@/constants/routes";
import PageNotFound from "@/components/common/PageNotFound";
import { Feature } from "@mds/common/utils/featureFlag";
import { useFeatureFlag } from "@mds/common/providers/featureFlags/useFeatureFlag";

const AdminDashboardRoutes = () => {
  const featureFlags = useFeatureFlag();
  const mineSearchEnabled = featureFlags?.isFeatureEnabled?.(Feature.MINE_SEARCH) ?? false;

  return (
    <Switch>
      {mineSearchEnabled && (
        <Route
          exact
          path={routes.ADMIN_MINE_SEARCH_INDEXING.route}
          component={routes.ADMIN_MINE_SEARCH_INDEXING.component}
        />
      )}
      <Route
        exact
        path={routes.ADMIN_MANAGE_MINESPACE_USERS.route}
        component={routes.ADMIN_MANAGE_MINESPACE_USERS.component}
      />
      <Route
        exact
        path={routes.ADMIN_VERIFIED_MINES.route}
        component={routes.ADMIN_VERIFIED_MINES.component}
      />
      <Route component={PageNotFound} />
    </Switch>
  );
};

export default AdminDashboardRoutes;
