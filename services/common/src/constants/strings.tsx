/* eslint-disable react/jsx-key */
import React from "react";
import { MINE_REPORT_SUBMISSION_CODES, PROJECT_SUMMARY_STATUS_CODES } from "./enums";
// reusable messages for error handling, validations, null-screens, etc.
export const ERROR = "Error.";
export const ERROR_CANCELED =
  "Can't complete this request. Please notify mds@gov.bc.ca if this problem persists.";
export const LOADING = "Loading...";
export const TRY_AGAIN = "Please try again later";
export const NO_DATA = "No data available";
export const NO_COORDINATES = "This mine does not contain valid coordinates";
export const NO_MINE_MANAGER = "No assigned mine manager";
export const NO_PREV_MINE_MANAGER = "No previous mine managers found";
export const NO_PERMITTEE = "No assigned permittee";
export const NO_PERMIT = "No permit information available";
export const NO_SECURITIES = "No security information available";
export const NO_APPROVED_VARIANCE = "There are no approved variances";
export const NO_VARIANCE_APPLICATIONS = "There are no pending variance applications";
export const NO_APPLICATION = "No application information available";
export const ADD_MINE_MANAGER = "Please add mine manager below";
export const ADD_PARTY = "Please create party below";
export const NO_RESULTS = "No results found";
export const NO_NRIS_INSPECTIONS = "No inspections in NRIS";
export const NO_EPIC_INFORMATION = "No Information on EPIC for this Mine.";
export const MAP_UNAVAILABLE = [
  "The BC Geographic Warehouse (BCGW) map layers used in this application are unavailable at this time.",
  "Please notify ",
  <b>mds@gov.bc.ca</b>,
  " if this problem persists.",
];

export const UNAUTHORIZED = "You do not have permission to access this site";
export const UNAUTHORIZED_PAGE = "You do not have permission to access this page";
// to get HTML to render in a React String you send the string as a list of its parts, a mix of HTML and strings.
export const CONTACT_ADMIN = [
  "Contact your system administrator at ",
  <b key="contact-admin">mds@gov.bc.ca</b>,
  " to request access",
];
export const MMO_EMAIL = "permrecl@gov.bc.ca";
export const EMPTY_FIELD = "N/A";
export const UNKNOWN = "Unknown";
export const EMPTY = "";
export const ZERO = "0.00";
export const UNASSIGNED = "Unassigned";
export const NOT_STARTED = "Not Started";
export const DATE_FORMAT = "YYYY-MM-DD";

// default coordinates for center of BC
export const DEFAULT_LAT = 53.7267;
export const DEFAULT_LONG = -127.6476;
export const DEFAULT_ZOOM = 6;
export const HIGH_ZOOM = 14;

// default url values
export const DEFAULT_PAGE = "1";
export const DEFAULT_PER_PAGE = "10";
export const MAX_PER_PAGE = 1000000000;
export const DEFAULT_DASHBOARD_PARAMS = "?page=1&per_page=10";
export const DEFAULT_MAJOR_PROJECTS_DASHBOARD_PARAMS = "&sort_field=update_timestamp&sort_dir=desc";

// The NoW permit document renders conditions up to this many levels deep (matches the core-api limit).
// Only applies to NoW permits and standard conditions, extracted permits can be nested deeper.
export const MAX_PERMIT_CONDITION_LEVELS = 9;
export const MAX_PERMIT_CONDITION_LEVELS_MESSAGE =
  "Permit conditions support a maximum of 9 levels, a condition plus 8 levels of sub-conditions";

// mine types
export const MAJOR_MINE = "Major mine";
export const REGIONAL_MINE = "Regional mine";

export const VARIANCE_APPLICATION_CODE = "REV";
export const VARIANCE_DECISION_CODE = "RFD";
export const VARIANCE_APPROVED_CODE = "APP";
export const VARIANCE_DENIED_CODE = "DEN";

export const INCIDENT_DOCUMENT_TYPES = {
  initial: "INI",
  final: "FIN",
  internalMinistry: "INM",
};

export const INCIDENT_DETERMINATION_TYPES = {
  pending: "PEN",
  notADangerousOccurance: "NDO",
  dangerousOccurance: "DO",
};

export const INCIDENT_FOLLOWUP_ACTIONS = {
  miu: "MIU",
  none: "NO",
  unknown: "HUK",
  inspectorInvestigation: "INS",
};

export const INCIDENT_CONTACT_METHOD_OPTIONS = [
  { label: "Phone", value: "PHN" },
  { label: "Email", value: "EML" },
  { label: "In Person", value: "INP" },
  { label: "Direct phone", value: "PHN", inspectorOnly: true },
  { label: "Direct email", value: "EML", inspectorOnly: true },
  { label: "Ministry reporting phone line", value: "MRP", inspectorOnly: true },
  { label: "Ministry reporting email", value: "MRE", inspectorOnly: true },
];

export const BUSINESS_ROLES = {
  inspector: "INS",
  projectLead: "PRL",
  consultationAdvisor: "CNA",
};

export const MINESPACE_POSITIONS = [
  { label: "Permittee", value: "PMT" },
  { label: "Mine Manager", value: "MMG" },
  { label: "MineSpace Administrator", value: "ADM" },
  { label: "Employee", value: "EMP" },
  { label: "Contractor/Consultant", value: "CON" },
  { label: "Agent", value: "AGT" },
];
// not a valid role, used only for the form on MS
export const NULL_MINESPACE_POSITION = { label: "General Public/Researcher", value: "NUL" };

export const NOT_APPLICABLE = "N/A";

// MDS email
export const MDS_EMAIL = "mds@gov.bc.ca";

export const MINE_REPORTS_TYPE = {
  codeRequiredReports: "CRR",
  permitRequiredReports: "PRR",
  tailingsReports: "TAR",
};

export const E_REFERRALS_URL =
  "https://j200.gov.bc.ca/int/ereferral/Default.aspx?PosseMenuName=EIMain";

export const MINISTRY_INSPECTION_MAPPER_BASE_URL =
  "https://governmentofbc.maps.arcgis.com/apps/webappviewer/index.html?id=f024193c07a04a28b678170e1e2046f6";

export const PERMIT_AMENDMENT_TYPES = {
  original: "OGP",
  amendment: "AMD",
  amalgamated: "ALG",
};

export const BOOLEAN_DROPDOWN_OPTIONS = [
  { value: "false", label: "No" },
  { value: "true", label: "Yes" },
];

export const BOOLEAN_OPTIONS_HASH = {
  false: "No",
  true: "Yes",
  null: EMPTY_FIELD,
};

export const APPLICATION_TYPES_BY_PERMIT_PREFIX = {
  P: ["PLA"],
  G: ["SAG"],
  M: ["MIN"],
  C: ["COL"],
  Q: ["QCA", "QIM"],
};

export const NOTICE_OF_DEPARTURE_DOCUMENT_TYPE = {
  CHECKLIST: "checklist",
  OTHER: "other",
  DECISION: "decision",
};

export const NOTICE_OF_DEPARTURE_TYPE = {
  non_substantial: "Non Substantial",
  potentially_substantial: "Potentially Substantial",
};

export const NOTICE_OF_DEPARTURE_TYPE_VALUES = {
  non_substantial: "non_substantial",
  potentially_substantial: "potentially_substantial",
};

export const NOTICE_OF_DEPARTURE_STATUS = {
  pending_review: "Pending Review",
  in_review: "In Review",
  information_required: "Information Required",
  self_determined_non_substantial: "Self Determined Non Substantial",
  determined_non_substantial: "Determined Non Substantial",
  determined_substantial: "Determined Substantial",
  withdrawn: "Withdrawn",
};

export const NOTICE_OF_DEPARTURE_STATUS_VALUES = {
  pending_review: "pending_review",
  in_review: "in_review",
  information_required: "information_required",
  self_determined_non_substantial: "self_determined_non_substantial",
  determined_non_substantial: "determined_non_substantial",
  determined_substantial: "determined_substantial",
  withdrawn: "withdrawn",
  self_authorized: "self_authorized",
};

export const NOD_TYPE_FIELD_VALUE = {
  POTENTIALLY_SUBSTANTIAL: "potentially_substantial",
  NON_SUBSTANTIAL: "non_substantial",
};

export const CALLOUT_SEVERITY = {
  info: "info",
  success: "success",
  warning: "warning",
  danger: "danger",
};

export const SPATIAL_DATA_STANDARDS_URL =
  "https://www2.gov.bc.ca/gov/content/industry/mineral-exploration-mining/permitting/mine-exploration/now-application-mapping-requirements#datarequirements";

export const MAJOR_MINES_APPLICATION_DOCUMENT_TYPE = {
  PRIMARY: "primary_documents",
  SPATIAL: "spatial_documents",
  SUPPORTING: "supporting_documents",
  APPENDIX: "appendix_documents"
};

export const MAJOR_MINES_APPLICATION_DOCUMENT_TYPE_CODE = {
  PRIMARY: "PRM",
  SPATIAL: "SPT",
  SUPPORTING: "SPR",
  APPENDIX: "APX"
};

export const MAJOR_MINES_APPLICATION_DOCUMENT_SUBTYPE_CODE = {
  APX: {
    INE: "Indigenous Nation Engagement",
    BIF: "Baseline Information",
    MIP: "Mine Plan",
    RCP: "Reclamation and Closure Plan",
    WQM: "Water Quality Mitigation and Water Modeling",
    EDE: "Effluent Discharges to the Environment",
    EEA: "Environmental Effects Assessment",
    EMO: "Environmental Monitoring",
    MGP: "Management Plans",
    RLE: "Reclamation Liability Cost Estimate"
  },
  SPR: {
    QPD: "Qualified Professional Declaration Form",
    TOC: "Table of Concordance",
    SPR: "Supporting Documents",
    CIF: "Confidential Information"
  }
};

export const MAJOR_MINES_APPLICATION_DOCUMENT_TYPE_CODE_LOCATION = {
  PRM: "Primary Document",
  SPT: "Spatial Component",
  SPR: "Supporting Document",
  APX: "Appendix Document"
};

export const PROJECT_SUMMARY_DOCUMENT_TYPE = {
  GENERAL: "general",
  LOCATION_MAP: "location_map",
  DISCHARGE_FACTOR_AMENDMENT: "discharge_factor_amendment",
  SUPPORTING: "supporting_documents",
};

export const PROJECT_SUMMARY_DOCUMENT_TYPE_CODE = {
  GENERAL: "GEN",
  LOCATION_MAP: "MAP",
  DISCHARGE_FACTOR: "DFA",
  SUPPORTING: "SPR",
  SPATIAL: "SPT",
  CONSENT_LETTER: "CSL",
  CLAUSE_AMENDMENT_FORM: "CAF",
  EXEMPTION_LETTER: "EXL",
  CHANGE_OF_OWNERSHIP_NAME_OR_ADDRESS_FORM: "CON",
};

export const PROJECT_SUMMARY_DOCUMENT_TYPE_CODE_STATE = {
  SPT: "spatial_documents",
  SPR: "support_documents",
  MAP: "location_documents",
  GEN: "general_documents",
  EXL: "exemption_documents",
  DFA: "discharge_documents",
  CSL: "consent_documents",
  CON: "change_ownership_name_documents",
  CAF: "clause_amendment_documents",
};

export const PROJECT_SUMMARY_DOCUMENT_TYPE_CODE_LOCATION = {
  GEN: "General",
  MAP: "Location Map",
  DFA: "Discharge Factor",
  SPR: "Supporting Documents",
};

export const PROJECT_DECISION_PACKAGE_DOCUMENT_TYPE = {
  DECISION: "decision_package",
  ADDITIONAL: "additional_government",
  INTERNAL: "internal_ministry",
};

export const PROJECT_DECISION_PACKAGE_DOCUMENT_TYPE_CODE = {
  DECISION: "DEC",
  ADDITIONAL: "ADG",
  INTERNAL: "INM",
};

export const PROJECT_DECISION_PACKAGE_DOCUMENT_TYPE_CODE_LOCATION = {
  DCP: "Decision Package",
  ADG: "Additional Government",
  INM: "Internal Ministry",
};

export const INFORMATION_REQUIREMENTS_TABLE_DOCUMENT_TYPE = {
  TEMPLATE: "template",
};

export const INFORMATION_REQUIREMENTS_TABLE_DOCUMENT_TYPE_CODE = {
  TEMPLATE: "TEM",
};

export const INFORMATION_REQUIREMENTS_TABLE_DOCUMENT_TYPE_CODE_LOCATION = {
  TEM: "Template",
};

export const CATEGORY_CODE = {
  PRM: "Primary Document",
  APX: "Appendix Document",
  SPT: "Spatial Component",
  SPR: "Supporting Document",
  GEN: "General",
  DCP: "Decision Package",
  ADG: "Additional Government",
  INM: "Internal Ministry",
  TEM: "Template",
};

export const FACILITY_TYPES = [
  { value: "tailings_storage_facility", label: "Tailing Storage Facility" },
];

export const TSF_TYPES = [
  { value: "conventional", label: "Conventional (impounded by dams)" },
  { value: "dry_stacking", label: "Filtered/Dry stack" },
  { value: "pit", label: "In-Pit" },
  { value: "lake", label: "In-Lake" },
  { value: "other", label: "Other" },
];

export const STORAGE_LOCATION = [
  { value: "above_ground", label: "Above Ground" },
  { value: "below_ground", label: "Underground" },
];

export const TSF_INDEPENDENT_TAILINGS_REVIEW_BOARD = [
  { value: "YES", label: "Yes" },
  { value: "NO", label: "No" },
];

export const TSF_OPERATING_STATUS_CODE = [
  { value: "CON", label: "Construction" },
  { value: "OPT", label: "Operation" },
  { value: "CAM", label: "Care and Maintenance" },
  { value: "CLT", label: "Closure - Transition" },
  { value: "CLA", label: "Closure - Active Care" },
  { value: "CLP", label: "Closure - Passive Care" },
];

export const CONSEQUENCE_CLASSIFICATION_STATUS_CODE = [
  { value: "LOW", label: "Low" },
  { value: "SIG", label: "Significant" },
  { value: "HIG", label: "High" },
  { value: "VHIG", label: "Very High" },
  { value: "EXT", label: "Extreme" },
  { value: "NRT", label: "Not Rated" },
];

export const CONSEQUENCE_CLASSIFICATION_CODE_HASH = {
  LOW: "Low",
  SIG: "Significant",
  HIG: "High",
  VHIG: "Very High",
  EXT: "Extreme",
  NRT: "Not Rated",
};

export const CONSEQUENCE_CLASSIFICATION_RANK_HASH = {
  NRT: 0,
  LOW: 1,
  SIG: 2,
  HIG: 3,
  VHIG: 4,
  EXT: 5,
};

export const DAM_TYPES = [{ value: "dam", label: "Dam" }];

export const DAM_TYPES_HASH = {
  dam: "Dam",
};

export const DAM_OPERATING_STATUS = [
  { value: "construction", label: "Construction" },
  { value: "operation", label: "Operation" },
  { value: "care_and_maintenance", label: "Care and Maintenance" },
  { value: "closure_transition", label: "Closure - Transition" },
  { value: "closure_active_care", label: "Closure - Active Care" },
  { value: "closure_passive_care", label: "Closure - Passive Care" },
];

export const DAM_OPERATING_STATUS_HASH = {
  construction: "Construction",
  operation: "Operation",
  care_and_maintenance: "Care and Maintenance",
  closure_transition: "Closure - Transition",
  closure_active_care: "Closure - Active Care",
  closure_passive_care: "Closure - Passive Care",
};

export const MINISTRY_ACKNOWLEDGED_STATUS = {
  not_acknowledged: "Not acknowledged",
  acknowledged: "Acknowledged",
};
export const PARTY_APPOINTMENT_STATUS = {
  pending: "Pending",
  active: "Active",
  inactive: "Inactive",
};

export const ESUP_DOCUMENT_GENERATED_TYPES = {
  PER: "Explosives Storage and Use Permit",
  LET: "Permit Enclosed Letter",
};

export const BC_TIMEZONE_NAMES = ["Canada/Pacific", "Canada/Mountain", "Canada/Yukon"];

// "Display name": [corresponding zones as picked up by moment]
// the "Canada/*" TZs are valid, and what we want to display, but browser picks up "America/*"
export const CANADA_TIMEZONE_MAP = {
  // PDT (DST) -700
  "Canada/Pacific": ["America/Vancouver"],
  // MST (no DST) -700
  "Canada/Yukon": [
    "America/Creston",
    "America/Dawson",
    "America/Dawson_Creek",
    "America/Fort_Nelson",
    "America/Phoenix",
    "America/Whitehorse",
  ],
  // MDT (DST) -600
  "Canada/Mountain": [
    "America/Cambridge_Bay",
    "America/Edmonton",
    "America/Inuvik",
    "America/Yellowknife",
  ],
  // CST (no DST) -600
  "Canada/Saskatchewan": ["America/Regina", "America/Swift_Current"],
  // CDT (DST) -500
  "Canada/Central": ["America/Winnipeg", "America/Rankin_Inlet", "America/Resolute"],
  // EDT (DST) -400
  "Canada/Eastern": ["America/Toronto", "America/Iqaluit"],
  // ADT (DST) -300
  "Canada/Atlantic": [
    "America/Halifax",
    "America/Moncton",
    "America/Glace_Bay",
    "America/Goose_Bay",
  ],
  // NDT (DST) -230
  "Canada/Newfoundland": ["America/St_Johns"],
};

export const DEFAULT_TIMEZONE = "Canada/Pacific";

export const DATETIME_TZ_INPUT_FORMAT = "YYYY-MM-DD HH:mm Z z";
export const DATE_TZ_INPUT_FORMAT = "YYYY-MM-DD Z z";
export const DATETIME_TZ_FORMAT = "MMM DD YYYY, HH:mm (z)";

export const MINE_REPORT_STATUS_HASH = {
  [MINE_REPORT_SUBMISSION_CODES.NRQ]: "Not Requested",
  [MINE_REPORT_SUBMISSION_CODES.REQ]: "Changes Requested",
  [MINE_REPORT_SUBMISSION_CODES.REC]: "Changes Received",
  [MINE_REPORT_SUBMISSION_CODES.ACC]: "Accepted",
  [MINE_REPORT_SUBMISSION_CODES.INI]: "Received",
  [MINE_REPORT_SUBMISSION_CODES.NON]: "Report Requested",
  [MINE_REPORT_SUBMISSION_CODES.WTD]: "Withdrawn",
};

export const VC_ACTIVE_CREDENTIAL_STATES = ["credential_acked", "credential-issued", "done"];

export const CONTACTS_COUNTRY_OPTIONS = [
  { value: "CAN", label: "Canada" },
  { value: "USA", label: "United States" },
  { value: "INT", label: "International" },
];

export const PROJECT_SUMMARY_WITH_AMS_SUBMISSION_SECTION = "declaration";
export const AMS_STATUS_CODES_SUCCESS = "success";
export const AMS_STATUS_CODE_FAIL = "fail";
export const AMS_STATUS_CODE_ERROR = "error";
export const AMS_STATUS_CODE_WARNING = "warning";
export const AMS_STATUS_CODE_DEFAULT = "default";

export const AMS_APPROVED_STATUSES = {
  "Approved": "Approved",
  "Completed": "Completed",
  "New": "New",
};

export const AMS_WARNING_STATUSES = {
  "Review and Decision": "Review and Decision",
  "Pending Customer": "Pending Customer",
  "Pending Final Application": "Pending Final Application",
  "Pending Suspension": "Pending Suspension",
  "Preliminary Application Review": "Preliminary Application Review",
  "Preliminary Withdrawal Review": "Preliminary Withdrawal Review",
  "Reinstated": "Reinstated",
  "Review Complete": "Review Complete",
};

export const AMS_STOPPED_STATUSES = {
  "Expired": "Expired",
  "Rejected": "AMS Rejected",
  "Suspended": "Suspended",
  "Withdrawn": "Withdrawn",
};

export const AMS_STATUSES_TYPES: { [key: string]: "success" | "warning" | "error" | "default" } = {
  "Approved": "success",
  "Completed": "success",
  "New": "success",

  "Review and Decision": "warning",
  "Pending Customer": "warning",
  "Pending Final Application": "warning",
  "Pending Suspension": "warning",
  "Preliminary Application Review": "warning",
  "Preliminary Withdrawal Review": "warning",
  "Reinstated": "warning",
  "Review Complete": "warning",

  "Expired": "error",
  "AMS Rejected": "error",
  "Suspended": "error",
  "Withdrawn": "error",

  "N/A": "default"
};

export const PROJECT_STATUS_SEVERITY: { [key: string]: "success" | "warning" | "error" | "default" } = {
  [PROJECT_SUMMARY_STATUS_CODES.ASG]: "success",
  [PROJECT_SUMMARY_STATUS_CODES.SUB]: "success",
  [PROJECT_SUMMARY_STATUS_CODES.COM]: "success",
  [PROJECT_SUMMARY_STATUS_CODES.DFT]: "warning",
  [PROJECT_SUMMARY_STATUS_CODES.CHR]: "warning",
  [PROJECT_SUMMARY_STATUS_CODES.UNR]: "warning",
  [PROJECT_SUMMARY_STATUS_CODES.OHD]: "error",
  [PROJECT_SUMMARY_STATUS_CODES.WDN]: "error",
}

export const ENVIRONMENTAL_MANAGMENT_ACT = "ENVIRONMENTAL_MANAGMENT_ACT";
export const WATER_SUSTAINABILITY_ACT = "WATER_SUSTAINABILITY_ACT";

export const DISCHARGE_FACTOR_FORM_NEW =
  "https://www2.gov.bc.ca/assets/gov/environment/waste-management/waste-discharge-authorization/guides/forms/epd-ema-03_new_auth_discharge_factors_application_form.pdf";
export const DISCHARGE_FACTOR_FORM_AMENDMENT =
  "https://www2.gov.bc.ca/assets/gov/environment/waste-management/waste-discharge-authorization/guides/forms/epd-ema-06_amend_discharge_factor_amendment_form.pdf";

export const WASTE_DISCHARGE_NEW_AUTHORIZATIONS_URL =
  "https://www2.gov.bc.ca/gov/content/environment/waste-management/waste-discharge-authorization/apply";
export const WASTE_DISCHARGE_AMENDMENT_AUTHORIZATIONS_URL =
  "https://www2.gov.bc.ca/gov/content/environment/waste-management/waste-discharge-authorization/change";
export const WASTE_DISCHARGE_AUTHORIZATION_PROCESS =
  "https://www2.gov.bc.ca/gov/content/environment/waste-management/waste-discharge-authorization/process";

export const AMS_ENVIRONMENT_PUBLIC_DOCUMENT_SEARCH_URL =
  "https://j200.gov.bc.ca/pub/ams/Default.aspx?PossePresentation=DocumentSearch";

export const MAJOR_MINE_AUTH_GUIDE_URL =
  "https://www2.gov.bc.ca/assets/gov/farming-natural-resources-and-industry/mineral-exploration-mining/documents/permitting/mmpo/major_mines_auth_guide.pdf";

export const JOINT_APPLICATION_INFORMATION_REQUIREMENTS_GUIDE_URL =
  "https://www2.gov.bc.ca/assets/gov/farming-natural-resources-and-industry/mineral-exploration-mining/documents/permitting/joint_application_information_requirements.pdf";

export const MINES_ACT_INCLUDES_EMA_AUTH_TEXT =
  "This application package includes authorization documents related to the ";

export const MINES_ACT_ENSURE_REVIEW_EMA_AUTH_TEXT =
  "Please ensure that these files are reviewed alongside the main submission, as they may contain critical permitting information relevant to your inspection or assessment.";

export const REPORT_REGULATORY_AUTHORITY_CODES_HASH = {
  CPO: "Chief Permitting Officer",
  CIM: "Chief Inspector of Mines",
  Both: "Both",
  NONE: "Not Specified",
};

export const REPORT_MINISTRY_RECIPIENT_HASH = {
  MMO: "Major Mines Office",
  HS: "Health and Safety",
  RO: "Regional Office",
  MOE: "Ministry of Environment",
};

export const REPORT_FREQUENCY_HASH = {
  "Monthly": 1,
  "Quarterly": 4,
  "Semi-Annually": 6,
  "Annually": 12,
  "Bi-Annually": 24,
  "Every 5 Years": 60,
  "Not Specified": 0,
};

export const AMS_ENVIRONMENTAL_MANAGEMENT_ACT_TYPES_TEXT = {
  "AIR_EMISSIONS_DISCHARGE_PERMIT": "Air Emissions Discharge Permit",
  "EFFLUENT_DISCHARGE_PERMIT": "Effluent Discharge Permit",
  "REFUSE_DISCHARGE_PERMIT": "Refuse Discharge Permit",
  "MUNICIPAL_WASTEWATER_REGULATION": "Municipal Wastewater Regulation",
}

export const AMS_AUTHORIZATION_TYPES_TEXT = {
  "NEW": "New",
  "AMENDMENT": "Amendment",
}

export const LATITUDE_FORMAT_MESSAGE = "Must be between 47 and 60 with no more than 7 decimal places";
export const LONGITUDE_FORMAT_MESSAGE = "Must be between -113 and -140 with no more than 7 decimal places";
