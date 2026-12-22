import {
  MINE_CONTACTS,
  MINE_DASHBOARD,
  MINE_PERMITS,
  MINE_REPORTS,
  NOTICE_OF_DEPARTURE,
  PARTY_PROFILE,
  REPORT_VIEW_EDIT,
  VIEW_MINE_PERMIT,
  VIEW_NOTICE_OF_WORK_APPLICATION,
} from "@/constants/routes";

type MineSearchLinkBuilder = (sourceGuid: string, mineGuid: string) => string;

const encode = (value: string) => encodeURIComponent(value);

const sourceLinks: Record<string, MineSearchLinkBuilder> = {
  mine_summary: (_sourceGuid, mineGuid) => MINE_DASHBOARD.dynamicRoute(encode(mineGuid)),
  permit: (sourceGuid, mineGuid) =>
    VIEW_MINE_PERMIT.dynamicRoute(encode(mineGuid), encode(sourceGuid)),
  permit_amendment: (_sourceGuid, mineGuid) => MINE_PERMITS.dynamicRoute(encode(mineGuid)),
  permit_condition: (_sourceGuid, mineGuid) => MINE_PERMITS.dynamicRoute(encode(mineGuid)),
  required_report: (sourceGuid, mineGuid) =>
    REPORT_VIEW_EDIT.dynamicRoute(encode(mineGuid), encode(sourceGuid)),
  report_submission: (_sourceGuid, mineGuid) =>
    MINE_REPORTS.dynamicRoute(encode(mineGuid), "all", {}),
  party_appointment: (_sourceGuid, mineGuid) => MINE_CONTACTS.dynamicRoute(encode(mineGuid)),
  party: (sourceGuid) => PARTY_PROFILE.dynamicRoute(encode(sourceGuid)),
  explosives_permit: (_sourceGuid, mineGuid) => MINE_PERMITS.dynamicRoute(encode(mineGuid)),
  notice_of_departure: (sourceGuid, mineGuid) =>
    NOTICE_OF_DEPARTURE.dynamicRoute(encode(mineGuid), encode(sourceGuid)),
  now_application: (sourceGuid) =>
    VIEW_NOTICE_OF_WORK_APPLICATION.dynamicRoute(encode(sourceGuid), "application"),
};

export const mineSearchLinks: Record<string, MineSearchLinkBuilder> = sourceLinks;

export const getMineSearchLink = (
  sourceType?: string,
  sourceGuid?: string,
  mineGuid?: string
): string | undefined => {
  if (!sourceType || !mineGuid) return undefined;
  const buildLink = sourceLinks[sourceType];
  if (!buildLink) return undefined;
  if (
    ["permit", "required_report", "party", "notice_of_departure", "now_application"].includes(
      sourceType
    ) &&
    !sourceGuid
  ) {
    return undefined;
  }
  return buildLink(sourceGuid ?? "", mineGuid);
};
