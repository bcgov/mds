import React, { ReactNode, useState } from "react";
import { Badge, Button, Drawer, Tag } from "antd";

type IndexStatusBadge = "default" | "processing" | "success" | "warning" | "error";

interface IndexStatusDrawerProps {
  statusLabel: string;
  badgeStatus: IndexStatusBadge;
  tagColor: string;
  title: ReactNode;
  children: ReactNode;
  triggerClassName?: string;
  drawerClassName?: string;
  drawerWidth?: number;
}

const IndexStatusDrawer: React.FC<IndexStatusDrawerProps> = ({
  statusLabel,
  badgeStatus,
  tagColor,
  title,
  children,
  triggerClassName,
  drawerClassName,
  drawerWidth = 480,
}) => {
  const [visible, setVisible] = useState(false);
  const buttonClassName = ["index-status-drawer__trigger", triggerClassName]
    .filter(Boolean)
    .join(" ");

  return (
    <>
      <Button
        className={buttonClassName}
        aria-label={`Indexing status: ${statusLabel}`}
        aria-haspopup="dialog"
        aria-expanded={visible}
        onClick={() => setVisible(true)}
      >
        <Badge status={badgeStatus} />
        <span>Index status</span>
        <Tag color={tagColor}>{statusLabel}</Tag>
      </Button>
      <Drawer
        open={visible}
        onClose={() => setVisible(false)}
        placement="right"
        width={drawerWidth}
        className={["index-status-drawer", drawerClassName].filter(Boolean).join(" ")}
        title={title}
      >
        {children}
      </Drawer>
    </>
  );
};

export default IndexStatusDrawer;
