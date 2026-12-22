import { getMineSearchLink } from "@/components/mine/Search/mineSearchLinks";

const mineGuid = "mine-guid";
const sourceGuid = "source-guid";

describe("getMineSearchLink", () => {
  it.each([
    ["mine_summary", "/mine-dashboard/mine-guid/"],
    ["permit", "/mine-dashboard/mine-guid/permits-and-approvals/permits/source-guid/overview"],
    ["permit_amendment", "/mine-dashboard/mine-guid/permits-and-approvals/permits"],
    ["permit_condition", "/mine-dashboard/mine-guid/permits-and-approvals/permits"],
    ["required_report", "/dashboard/reporting/mine/mine-guid/report/source-guid"],
    ["report_submission", "/mine-dashboard/mine-guid/required-reports/all?"],
    ["party_appointment", "/mine-dashboard/mine-guid/mine-information/contacts"],
    ["party", "/dashboard/source-guid/profile"],
    ["explosives_permit", "/mine-dashboard/mine-guid/permits-and-approvals/permits"],
    [
      "notice_of_departure",
      "/mine-dashboard/mine-guid/permits-and-approvals/notices-of-departure?nod=source-guid",
    ],
    ["now_application", "/dashboard/view-notice-of-work/app/source-guid/application"],
  ])("maps %s records to an existing Core route", (sourceType, expected) => {
    expect(getMineSearchLink(sourceType, sourceGuid, mineGuid)).toBe(expected);
  });

  it("encodes identifiers and omits links without a required GUID", () => {
    expect(getMineSearchLink("permit", "permit/one", "mine one")).toContain(
      "mine%20one"
    );
    expect(getMineSearchLink("permit", undefined, mineGuid)).toBeUndefined();
    expect(getMineSearchLink("unknown", sourceGuid, mineGuid)).toBeUndefined();
  });
});
