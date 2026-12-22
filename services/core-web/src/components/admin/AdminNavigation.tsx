import React, { FC } from "react";
import { Link } from "react-router-dom";
import { Menu } from "antd";
import { DownOutlined } from "@ant-design/icons";
import { includes } from "lodash";
import * as routes from "@/constants/routes";
import { Feature } from "@mds/common/utils/featureFlag";
import { useFeatureFlag } from "@mds/common/providers/featureFlags/useFeatureFlag";

interface AdminNavigationProps {
  activeButton: string;
  openSubMenuKey: string[];
}

const AdminNavigation: FC<AdminNavigationProps> = (props) => {
  const featureFlags = useFeatureFlag();
  const mineSearchEnabled = featureFlags?.isFeatureEnabled?.(Feature.MINE_SEARCH) ?? false;
  const ifActiveButton = (route) => (includes(props.activeButton, route) ? "active-menu-btn" : "");

  const items = [
    ...(mineSearchEnabled
      ? [
          {
            label: "Mine Search",
            icon: <DownOutlined />,
            key: "submenu-mine-search",
            id: ifActiveButton("mine-search"),
            children: [
              {
                key: "mine-search-indexing",
                label: (
                  <Link to={routes.ADMIN_MINE_SEARCH_INDEXING.dynamicRoute()}>
                    Bulk indexing
                  </Link>
                ),
              },
            ],
          },
        ]
      : []),
    {
      label: "Mine Verification",
      icon: <DownOutlined />,
      key: "submenu-mine-verification",
      id: ifActiveButton("mine-verification"),
      children: [
        {
          key: "verified",
          label: (
            <Link to={routes.ADMIN_VERIFIED_MINES.dynamicRoute("verified")}>Verified Mines</Link>
          ),
        },
        {
          key: "unverified",
          label: (
            <Link to={routes.ADMIN_VERIFIED_MINES.dynamicRoute("unverified")}>
              UnVerified Mines
            </Link>
          ),
        },
      ],
    },
    {
      label: "MineSpace Management",
      icon: <DownOutlined />,
      key: "submenu-manage-minespace",
      id: ifActiveButton("manage-minespace"),
      children: [
        { key: "users", label: <Link to={routes.ADMIN_MANAGE_MINESPACE_USERS.route}>Users</Link> },
      ],
    },
  ];

  return (
    <Menu
      mode="horizontal"
      selectedKeys={props.openSubMenuKey}
      items={items}
      className="item-menu"
    />
  );
};

export default AdminNavigation;
