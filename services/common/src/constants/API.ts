import queryString from "query-string";

export const CORE_STATIC_CONTENT = "/exports/core-static-content";
export const EMAIL_PREVIEW = (template?) => `/email-preview${template ? `/${template}` : ""}`;

// Network URL's
export const MINE = "/mines";
export const MINE_LIST = "/mines";
export const SUBSCRIPTION = (mineGuid) => `/mines/${mineGuid}/subscribe`;
export const MINE_SUBSCRIPTION = "/mines/subscribe";
export const MINE_LIST_QUERY = (params) => `/mines${params}`;
export const PARTIES_LIST_QUERY = (params = {}) => `/parties?${queryString.stringify(params)}`;
export const MINE_MAP_LIST = "/mines/map-list";
export const MINE_BASIC_INFO_LIST = `/mines/basicinfo`;
export const PARTY = "/parties";
export const MANAGER = "/parties/managers";
export const PARTY_RELATIONSHIP = "/parties/mines";
export const PARTY_BC_REGISTRATION = (partyGuid) => `/parties/${partyGuid}/bc-registration`;
export const MERGE_PARTIES = () => `/parties/merge`;
export const PERMITTEE = "/permits/permittees";
export const MINE_NAME_LIST = (params = {}) => `/mines/search?${queryString.stringify(params)}`;
export const MINE_STATUS = "/mines/status";
export const MINE_REGION = "/mines/region";
export const MINE_COMPLIANCE_SUMMARY = (mine_guid) => `/mines/${mine_guid}/compliance/summary`;
export const MINE_TSFS = (mine_guid) => `/mines/${mine_guid}/tailings`;
export const MINE_TSF = (mine_guid, mine_tailings_storage_facility_guid) =>
  `/mines/${mine_guid}/tailings/${mine_tailings_storage_facility_guid}`;
export const DISTURBANCE_CODES = "/mines/disturbance-codes";
export const COMMODITY_CODES = "/mines/commodity-codes";
export const EDIT_TSF_REPORT = "";
export const MINE_DOCUMENTS = (mine_guid, params = {}) =>
  `/mines/${mine_guid}/documents?${queryString.stringify(params)}`;
export const ARCHIVE_MINE_DOCUMENTS = (mine_guid) => `/mines/${mine_guid}/documents/archive`;
export const MINE_TSF_REQUIRED_DOCUMENTS = "/required-documents?category=TSF";
export const MINE_TENURE_TYPES = "/mines/mine-tenure-type-codes";
export const MINE_TYPES = (mineGuid) => `/mines/${mineGuid}/mine-types`;
export const MINE_TYPES_DETAILS = "/mines/mine-types/details";
export const DOCUMENT_MANAGER_FILE_GET_URL = (token = {}) =>
  `/documents?${queryString.stringify(token)}`;
export const DOCUMENT_MANAGER_TOKEN_GET_URL = (documentManagerGuid) =>
  `/download-token/${documentManagerGuid}`;
export const DOCUMENT_MANAGER_DOCUMENT = (documentManagerGuid) =>
  `/documents/${documentManagerGuid}`;
export const DOCUMENT_MANAGER_DOCUMENT_VERSION = (
  documentManagerGuid,
  documentManagerVersionGuid
) => `/documents/${documentManagerGuid}/versions/${documentManagerVersionGuid}`;
export const MINESPACE_USER = (mine_guid?) =>
  `/users/minespace${mine_guid ? `?${queryString.stringify({ mine_guid })}` : ""}`;
export const UPDATE_MINESPACE_USER = (id) => `/users/minespace/${id}`;
export const NEW_MINESPACE_USER_MINES = (params = {}) =>
  `/users/minespace/mines?${queryString.stringify(params)}`;
export const NEW_MINESPACE_USER_DOCUMENTS = `/users/minespace/documents`;
export const NEW_MINESPACE_USER_ACCESS_REQUEST = `/users/minespace/access-request`;
export const PROVINCE_CODES = "/parties/sub-division-codes";

// MCM contacts
export const MINISTRY_CONTACTS = "/ministry-contacts";
export const DISTRIBUTION_LISTS = "/ministry-contacts/distribution-lists";
export const MINISTRY_CONTACTS_BY_REGION = (region, isMajorMine) =>
  `/ministry-contacts/${region}/contacts?is_major_mine=${isMajorMine}`;
export const MINISTRY_CONTACT = (guid) => `/ministry-contacts/${guid}`;

export const MINE_VERIFIED_STATUSES = (params = {}) =>
  `/mines/verified-status?${queryString.stringify(params)}`;
export const MINE_VERIFIED_STATUS = (mine_guid) => `/mines/${mine_guid}/verified-status`;

// Permits
export const PERMIT_STATUS_CODES = () => `/mines/permits/status-codes`;
export const PERMITS = (mineGuid) => `/mines/${mineGuid}/permits`;
export const PERMIT_AMENDMENTS = (mineGuid, permitGuid) =>
  `/mines/${mineGuid}/permits/${permitGuid}/amendments`;
export const PERMIT_AMENDMENT = (mineGuid, permitGuid, permitAmendmentGuid) =>
  `/mines/${mineGuid}/permits/${permitGuid}/amendments/${permitAmendmentGuid}`;
export const PERMIT_CONDITIONS_DATA = (mineGuid, permitGuid, permitAmendmentGuid) =>
  `/mines/${mineGuid}/permits/${permitGuid}/amendments/${permitAmendmentGuid}/conditions-data`;

export const PERMIT_AMENDMENT_VC = (mineGuid, permitGuid, permitAmendmentGuid) =>
  `/mines/${mineGuid}/permits/${permitGuid}/amendments/${permitAmendmentGuid}/verifiable-credential`;
export const MINES_ACT_PERMITS_VC_LIST = (partyGuid: string) =>
  `/verifiable-credentials/${partyGuid}/mines-act-permits`;
export const CREDENTIAL_EXCHANGE_DETAIL = (partyGuid: string, credExchId: string) =>
  `/verifiable-credentials/${partyGuid}/mines-act-permits/${credExchId}/details`;
export const REVOKE_VERIFIABLE_CREDENTIAL = (partyGuid: string) =>
  `/verifiable-credentials/${partyGuid}/mines-act-permits/revoke`;

export const PERMIT_AMENDMENT_DOCUMENT = (
  mineGuid,
  permitGuid,
  permitAmendmentGuid,
  documentGuid
) =>
  `/mines/${mineGuid}/permits/${permitGuid}/amendments/${permitAmendmentGuid}/documents/${documentGuid}`;
export const PERMIT_DELETE = (mineGuid, permitGuid) => `/mines/${mineGuid}/permits/${permitGuid}`;
export const DRAFT_PERMITS = (mineGuid, nowApplicationGuid) =>
  `/mines/${mineGuid}/permits?now_application_guid=${nowApplicationGuid}`;
export const PERMIT_CONDITIONS = (mineGuid, permitGuid, permitAmendmentGuid) =>
  `/mines/${mineGuid}/permits/${permitGuid}/amendments/${permitAmendmentGuid}/conditions`;
export const PERMIT_CONDITION = (mineGuid, permitGuid, permitAmendmentGuid, permitConditionGuid) =>
  `/mines/${mineGuid}/permits/${permitGuid}/amendments/${permitAmendmentGuid}/conditions/${permitConditionGuid}`;

export const PERMIT_AMENDMENT_CONDITION_CATEGORIES = (mineGuid, permitGuid, permitAmendmentGuid) =>
  `/mines/${mineGuid}/permits/${permitGuid}/amendments/${permitAmendmentGuid}/condition-categories`;

export const STANDARD_PERMIT_CONDITIONS = (noticeOfWorkType) =>
  `/mines/permits/standard-conditions/${noticeOfWorkType}`;
export const STANDARD_PERMIT_CONDITION = (permitConditionGuid) =>
  `/mines/permits/standard-conditions/${permitConditionGuid}`;

export const PERMIT_CONDITION_TAGS = () => `/mines/permits/condition-tags`;
export const PERMIT_CONDITION_TAG = (tagGuid) => `/mines/permits/condition-tags/${tagGuid}`;
export const PERMIT_CONDITION_INSERT_TEMPLATE = (
  permitAmendmentGuid: string,
  standardPermitConditionGuid: string
) =>
  `/mines/permits/amendments/${permitAmendmentGuid}/standard_permit_conditions/${standardPermitConditionGuid}`;

export const PERMIT_AMENDMENT_CONDITION_ASSIGN_REVIEWER = (params?: {
  permit_amendment_id: number;
}) => `mines/permits/condition-category/assign-review-user?${queryString.stringify(params ?? {})}`;

export const PERMIT_SERVICE_EXTRACTION = `/mines/permits/condition-extraction`;
export const POLL_PERMIT_SERVICE_EXTRACTION = (taskId: string) =>
  `/mines/permits/condition-extraction/${taskId}`;

// Permits - Notices of Departure
export const NOTICES_OF_DEPARTURE = () => `/notices-of-departure`;
export const NOTICE_OF_DEPARTURE = (noticeOfDepartureGuid) =>
  `/notices-of-departure/${noticeOfDepartureGuid}`;
export const NOTICES_OF_DEPARTURE_DOCUMENTS = (noticeOfDepartureGuid) =>
  `/notices-of-departure/${noticeOfDepartureGuid}/documents`;
export const NOTICES_OF_DEPARTURE_DOCUMENT = (noticeOfDepartureGuid, documentGuid) =>
  `/notices-of-departure/${noticeOfDepartureGuid}/documents/${documentGuid}`;

// Explosive Storage & Use Permits
export const EXPLOSIVES_PERMITS = (mineGuid) => `/mines/${mineGuid}/explosives-permits`;
export const EXPLOSIVES_PERMIT = (mineGuid, explosivesPermitGuid) =>
  `/mines/${mineGuid}/explosives-permits/${explosivesPermitGuid}`;
export const EXPLOSIVES_PERMIT_DOCUMENTS = (mineGuid, guid) =>
  `/mines/${mineGuid}/explosives-permits/${guid}/documents`;
export const EXPLOSIVES_PERMIT_DOCUMENT_TYPE_OPTIONS = "/mines/explosives-permit-document-types";
export const CREATE_EXPLOSIVES_PERMIT_AMENDMENT = (mineGuid) =>
  `/mines/${mineGuid}/explosives-permits-amendment`;
export const EXPLOSIVES_PERMIT_AMENDMENT = (mineGuid, explosivesPermitGuid) =>
  `/mines/${mineGuid}/explosives-permits-amendment/${explosivesPermitGuid}`;

// Common
export const REPORT_ERROR = `/report-error`;

// EPIC Mine Information
export const EPIC_INFO = (mineGuid) => `/mines/${mineGuid}/epic`;

// Search
export const SEARCH = (params) =>
  params ? `/search?${queryString.stringify(params, { arrayFormat: "comma" })}` : "/search";
export const SEARCH_OPTIONS = "/search/options";
export const SIMPLE_SEARCH = "/search/simple";

export const PERMIT_CONDITION_SEARCH = "/search/permit-conditions";

export const NOW_APPLICATION_DOCUMENT_SEARCH = (nowApplicationGuid: string) =>
  `/now-applications/${nowApplicationGuid}/document-search`;
export const NOW_APPLICATION_DOCUMENT_INDEX = (nowApplicationGuid: string) =>
  `/now-applications/${nowApplicationGuid}/document-search/index`;
export const NOW_APPLICATION_DOCUMENT_INDEX_STATUS = (nowApplicationGuid: string) =>
  `/now-applications/${nowApplicationGuid}/document-search/index/status`;
export const MINE_SEARCH = (mineGuid: string) => `/mines/${mineGuid}/search`;
export const MINE_SEARCH_INDEX_SOURCES = (mineGuid: string) => `/mines/${mineGuid}/search/sources`;
export const MINE_SEARCH_INDEX = (mineGuid: string) => `/mines/${mineGuid}/search/index`;
export const MINE_SEARCH_INDEX_STATUS = (mineGuid: string) =>
  `/mines/${mineGuid}/search/index/status`;
export const MINE_SEARCH_BULK = "/mines/search/index/bulk";
export const MINE_SEARCH_BULK_RUNS = "/mines/search/index/runs";
export const MINE_SEARCH_BULK_RUN = (runId: string) => `/mines/search/index/runs/${runId}`;
export const MINE_SEARCH_BULK_RETRY = (runId: string) => `/mines/search/index/runs/${runId}/retry`;
export const MINE_SEARCH_MINE_PICKER = "/mines/search/index/mine-picker";

// Reporting
export const DASHBOARD = (dashboardId, type = "dashboard") => `/reporting/${type}/${dashboardId}`;

// Variances
export const COMPLIANCE_CODES = "/compliance/codes";
export const MINE_VARIANCES = (mineGuid) => `/mines/${mineGuid}/variances`;
export const VARIANCES = (params = {}) => `/variances?${queryString.stringify(params)}`;
export const VARIANCE = (mineGuid, varianceGuid) => `/mines/${mineGuid}/variances/${varianceGuid}`;
export const VARIANCE_DOCUMENTS = (mineGuid, varianceGuid) =>
  `/mines/${mineGuid}/variances/${varianceGuid}/documents`;
export const VARIANCE_DOCUMENT = (mineGuid, varianceGuid, documentManagerGuid) =>
  `/mines/${mineGuid}/variances/${varianceGuid}/documents/${documentManagerGuid}`;
export const VARIANCE_STATUS_CODES = "/variances/status-codes";
export const VARIANCE_DOCUMENT_CATEGORY_OPTIONS = "/variances/document-categories";

// Project & Project Summaries
export const PROJECTS = (mineGuid) => `/projects?${queryString.stringify({ mine_guid: mineGuid })}`;
export const PROJECT = (projectGuid) => `/projects/${projectGuid}`;
export const PROJECT_PROJECT_SUMMARIES = (projectGuid, params = {}) =>
  `/projects/${projectGuid}/project-summaries?${queryString.stringify(params)}`;
export const NEW_PROJECT_SUMMARY = () => "/projects/new/project-summaries/new";
export const PROJECT_SUMMARY = (projectGuid, projectSummaryGuid) =>
  `/projects/${projectGuid}/project-summaries/${projectSummaryGuid}`;
export const PROJECT_SUMMARY_DOCUMENTS = ({ projectGuid, projectSummaryGuid, mineGuid }) =>
  `/projects/${projectGuid}/project-summaries/${projectSummaryGuid}/documents?${queryString.stringify(
    { mine_guid: mineGuid }
  )}`;
export const PROJECT_LINKS = (projectGuid, projectLinkGuid = "") =>
  `/projects/${projectGuid}/project-link${projectLinkGuid ? "/" + projectLinkGuid : ""}`;

export const PROJECT_SUMMARY_MINISTRY_COMMENTS = (project_summary_guid) =>
  `/projects/${project_summary_guid}/ministry-comments`;

export const PROJECT_SUMMARY_ENVIRONMENT_AUTHORIZATION_STATUSES = () =>
  "/projects/project-summary-environment-authorization-statuses";

export const PROJECT_SUMMARY_ENVIRONMENT_FINAL_APPLICATION_GET = (
  projectSummaryGuid: string,
  project_summary_authorization_guid = ""
) =>
  `/projects/${projectSummaryGuid}/ams-final-application?${project_summary_authorization_guid ? queryString.stringify({ project_summary_authorization_guid }) : ""}`;

export const PROJECT_SUMMARY_ENVIRONMENT_FINAL_APPLICATION = (
  projectSummaryGuid: string,
  project_summary_authorization_guid = ""
) => `/projects/${projectSummaryGuid}/ams-final-application/${project_summary_authorization_guid}`;

export const PROJECT_SUMMARY_ENVIRONMENT_FINAL_APPLICATION_MINESPACE_EDITABILITY = (
  projectSummaryGuid: string,
  project_summary_authorization_guid = ""
) =>
  `/projects/${projectSummaryGuid}/ams-final-application/${project_summary_authorization_guid}/minespace-edit`;

export const PROJECT_SUMMARY_ENVIRONMENT_FINAL_APPLICATION_DOCUMENTS = (
  projectSummaryGuid: string
) => `/projects/${projectSummaryGuid}/ams-final-application/documents`;

//New file version upload
export const NEW_VERSION_DOCUMENTS = ({ mineGuid, mineDocumentGuid }) =>
  `/mines/${mineGuid}/documents/${mineDocumentGuid}/versions/upload`;
export const PROJECT_SUMMARY_DOCUMENT = (
  projectGuid,
  projectSummaryGuid,
  mineDocumentGuid,
  params = {}
) =>
  `/projects/${projectGuid}/project-summaries/${projectSummaryGuid}/documents/${mineDocumentGuid}?${queryString.stringify(
    params
  )}`;
export const DECISION_PACKAGE = () => `/`;
export const MAJOR_PROJECT_DASHBOARD = (params = {}) =>
  `/projects/dashboard?${queryString.stringify(params)}`;

// Information Requirements Table (IRT)
export const REQUIREMENT = (requirementGuid) => `/projects/requirements/${requirementGuid}`;
export const REQUIREMENTS = `/projects/requirements`;
export const INFORMATION_REQUIREMENTS_TABLE_TEMPLATE_DOWNLOAD = `/projects/information-requirements-table/template-download`;
export const INFORMATION_REQUIREMENTS_TABLE_DOCUMENTS = (projectGuid) =>
  `/projects/${projectGuid}/information-requirements-table/documents`;
export const INFORMATION_REQUIREMENTS_TABLE_DOCUMENT = (projectGuid, irtGuid, mineDocumentGuid) =>
  `/projects/${projectGuid}/information-requirements-table/${irtGuid}/documents/${mineDocumentGuid}`;
export const INFORMATION_REQUIREMENTS_TABLES = (projectGuid) =>
  `/projects/${projectGuid}/information-requirements-table`;
export const INFORMATION_REQUIREMENTS_TABLE = (projectGuid, irtGuid) =>
  `/projects/${projectGuid}/information-requirements-table/${irtGuid}`;

// Major mine application
export const MAJOR_MINE_APPLICATIONS = (projectGuid) =>
  `/projects/${projectGuid}/major-mine-application`;
export const MAJOR_MINE_APPLICATION = (projectGuid, majorMineApplicationGuid) =>
  `/projects/${projectGuid}/major-mine-application/${majorMineApplicationGuid}`;
export const MAJOR_MINE_APPLICATION_DOCUMENTS = (projectGuid) =>
  `/projects/${projectGuid}/major-mine-application/documents`;
export const MAJOR_MINE_APPLICATION_DOCUMENT = (
  projectGuid,
  majorMineApplicationGuid,
  mineDocumentGuid
) =>
  `/projects/${projectGuid}/major-mine-application/${majorMineApplicationGuid}/documents/${mineDocumentGuid}`;

// Project Decision Package
export const PROJECT_DECISION_PACKAGES = (projectGuid) =>
  `/projects/${projectGuid}/project-decision-package`;
export const PROJECT_DECISION_PACKAGE = (projectGuid, projectDecisionPackageGuid) =>
  `/projects/${projectGuid}/project-decision-package/${projectDecisionPackageGuid}`;
export const PROJECT_DECISION_PACKAGE_DOCUMENTS = (projectGuid) =>
  `/projects/${projectGuid}/project-decision-package/documents`;
export const PROJECT_DECISION_PACKAGE_DOCUMENT = (
  projectGuid,
  projectDecisionPackageGuid,
  mineDocumentGuid
) =>
  `/projects/${projectGuid}/project-decision-package/${projectDecisionPackageGuid}/documents/${mineDocumentGuid}`;

// Users
export const CORE_USER = "/users/core";

// Incidents
export const MINE_INCIDENTS = (mine_guid, params?) =>
  `/mines/${mine_guid}/incidents?${queryString.stringify(params)}`;
export const MINE_INCIDENT = (mineGuid, mine_incident_guid) =>
  `/mines/${mineGuid}/incidents/${mine_incident_guid}`;
export const MINE_INCIDENT_DOCUMENTS = (mineGuid) => `/mines/${mineGuid}/incidents/documents`;
export const MINE_INCIDENT_DOCUMENT = (mineGuid, mineIncidentGuid, mineDocumentGuid) =>
  `/mines/${mineGuid}/incidents/${mineIncidentGuid}/documents/${mineDocumentGuid}`;
export const INCIDENTS = (params = {}) => `/incidents?${queryString.stringify(params)}`;

export const INCIDENT_NOTE = (mineIncidentGuid, mineIncidentNoteGuid) =>
  `/incidents/${mineIncidentGuid}/notes/${mineIncidentNoteGuid}`;
export const INCIDENT_NOTES = (mineIncidentGuid) => `/incidents/${mineIncidentGuid}/notes`;
export const INCIDENT_FOLLOWUP_ACTIONS = `/incidents/followup-types`;
export const INCIDENT_DETERMINATION_TYPES = `/incidents/determination-types`;
export const INCIDENT_STATUS_CODES = `/incidents/status-codes`;
export const INCIDENT_DOCUMENT_TYPE = `/incidents/document-types`;
export const INCIDENT_CATEGORY_CODES = `/incidents/category-codes`;

// Documents
export const COMPLETE_MULTIPART_UPLOAD = (documentGuid) =>
  `/documents/${documentGuid}/complete-upload`;
export const COMPLETE_SPATIAL_BUNDLE = "/documents/complete-bundle";
export const CORE_API_DOCUMENT_BUNDLE = (mineGuid, bundleId) =>
  `/mines/${mineGuid}/document-bundle/${bundleId}`;

// Work Information
export const MINE_WORK_INFORMATIONS = (mineGuid) => `/mines/${mineGuid}/work-information`;
export const MINE_WORK_INFORMATION = (mineGuid, mineWorkInformationGuid) =>
  `/mines/${mineGuid}/work-information/${mineWorkInformationGuid}`;

// Reports
export const REPORTS = (params = {}) => `/mines/reports?${queryString.stringify(params)}`;
export const REPORT_SUBMISSIONS = (params?) =>
  `/mines/reports/submissions?${queryString.stringify(params)}`;
export const MINE_REPORT_DEFINITIONS = (params = {}) =>
  `/mines/reports/definitions?${queryString.stringify(params)}`;
export const EXPIRED_REPORT_DEFINITIONS = (mineReportDefinitionGuid: string) =>
  `/mines/reports/definition/${mineReportDefinitionGuid}`;
export const MINE_REPORT_DEFINITION = "/mines/reports/definitions";
export const MINE_REPORT_DUE_DATE_TYPES = "/mines/reports/due-date-types";
export const MINE_REPORTS = (mineGuid, params?) =>
  `/mines/${mineGuid}/reports?${queryString.stringify(params)}`;
export const MINE_UPCOMING_REPORTS = (mineGuid, params?) =>
  `/mines/${mineGuid}/reports?${queryString.stringify({ ...params, upcoming: true })}`;
export const MINE_REPORT = (mineGuid, mineReportGuid) =>
  `/mines/${mineGuid}/reports/${mineReportGuid}`;
export const MINE_REPORT_STATS = (mineGuid: string) => `/mines/${mineGuid}/reports/stats`;
export const MINE_REPORT_SUBMISSIONS = (
  params: { mine_report_guid?: string },
  latest_submission = true
) => {
  const queryParams = latest_submission ? { latest_submission, ...params } : params;
  return `/mines/reports/submissions?${queryString.stringify(queryParams)}`;
};
export const MINE_REPORT_DOCUMENT = (mineGuid) => `/mines/${mineGuid}/reports/documents`;
export const MINE_REPORT_COMMENTS = (mineGuid, reportGuid) =>
  `/mines/${mineGuid}/reports/${reportGuid}/comments`;
export const MINE_REPORT_COMMENT = (mineGuid, reportGuid, commentGuid) =>
  `/mines/${mineGuid}/reports/${reportGuid}/comments/${commentGuid}`;
export const MINE_REPORT_STATUS = "/mines/reports/status-codes";
export const MINE_REPORT_CATEGORY = "/mines/reports/category-codes";

export const MINE_REPORT_PERMIT_REQUIREMENT = (mineGuid) =>
  `/mines/${mineGuid}/reports/permit-requirements`;

export const STANDARD_REPORT_PERMIT_REQUIREMENT = `/mines/reports/standard-permit-requirements`;
// Compliance Codes
export const COMPLIANCE_CODE_LIST = (params = {}) =>
  `/compliance/codes?${queryString.stringify(params)}`;
export const COMPLIANCE_CODE_ADD = () => `/compliance/codes/create`;
export const COMPLIANCE_CODE_BULK_UPDATE = () => `/compliance/codes/update`;
export const COMPLIANCE_CODE_REPORT_XREF = (guid?: string) =>
  `/mines/reports/definitions/compliance-article/${guid}`;

// Notice Of Work
export const NOTICE_OF_WORK_APPLICATION_LIST = (params = {}) =>
  `/now-applications?${queryString.stringify(params)}`;
export const ADMINISTRATIVE_AMENDMENT_APPLICATION = `/now-applications/administrative-amendments`;
export const NOTICE_OF_WORK_APPLICATION = (applicationGuid) =>
  `/now-applications/${applicationGuid}`;
export const NOTICE_OF_WORK_APPLICATION_STATUS = (applicationGuid) =>
  `${NOTICE_OF_WORK_APPLICATION(applicationGuid)}/status`;
export const NOTICE_OF_WORK_DOCUMENT_FILE_GET_URL = (id, applicationGuid, token = {}) =>
  `/now-submissions/applications/${applicationGuid}/document/${id}?${queryString.stringify(token)}`;
export const NOTICE_OF_WORK_DOCUMENT_TOKEN_GET_URL = (id, applicationGuid) =>
  `/now-submissions/applications/${applicationGuid}/document/${id}/token`;
export const NOTICE_OF_WORK_APPLICATION_IMPORT = (applicationGuid) =>
  `/now-applications/${applicationGuid}/import`;
export const NOTICE_OF_WORK_IMPORT_SUBMISSION_DOCUMENTS_JOB = (applicationGuid) =>
  `${NOTICE_OF_WORK_APPLICATION(applicationGuid)}/import-submission-documents-job`;
export const NOTICE_OF_WORK_ACTIVITY_TYPE_OPTIONS = "/now-applications/activity-types";
export const NOTICE_OF_WORK_UNIT_TYPE_OPTIONS = "/now-applications/unit-types";
export const NOTICE_OF_WORK_APPLICATION_TYPE_OPTIONS = "/now-applications/application-types";
export const NOTICE_OF_WORK_APPLICATION_STATUS_OPTIONS =
  "/now-applications/application-status-codes";
export const NOW_APPLICATION_DOCUMENT_TYPE_OPTIONS = "/now-applications/application-document-types";
export const NOW_APPLICATION_EXPORT_DOCUMENT_TYPE_OPTIONS = "/now-applications/application-export";
export const NOW_UNDERGROUND_EXPLORATION_TYPE_OPTIONS =
  "/now-applications/underground-exploration-types";
export const NOTICE_OF_WORK_APPLICATION_PROGRESS = (applicationGuid, progressCode) =>
  `/now-applications/${applicationGuid}/progress/${progressCode}`;
export const NOTICE_OF_WORK_APPLICATION_REVIEW = (applicationGuid) =>
  `/now-applications/${applicationGuid}/reviews`;
export const NOTICE_OF_WORK_REFERRAL_PACKAGES = (applicationGuid) =>
  `/now-applications/${applicationGuid}/referral-packages`;
export const NOTICE_OF_WORK_CONSULTATION_PACKAGES = (applicationGuid) =>
  `/now-applications/${applicationGuid}/consultation-packages`;
export const NOTICE_OF_WORK_APPLICATION_REVIEW_TYPES = `/now-applications/review-types`;
export const NOW_APPLICATION_PROGRESS_STATUS_CODES =
  "/now-applications/application-progress-status-codes";
export const NOTICE_OF_WORK_DOCUMENT = (now_document_guid) =>
  `/now-applications/${now_document_guid}/document`;
export const NOTICE_OF_WORK_DOCUMENT_VERSION_UPLOAD = (applicationGuid, mineDocumentGuid) =>
  `/now-applications/${applicationGuid}/document/${mineDocumentGuid}/versions/upload`;
export const NOTICE_OF_WORK_DOCUMENT_VERSIONS = (applicationGuid, mineDocumentGuid) =>
  `/now-applications/${applicationGuid}/document/${mineDocumentGuid}/versions`;
export const NOTICE_OF_WORK_DOCUMENTS_ARCHIVE = (applicationGuid) =>
  `/now-applications/${applicationGuid}/documents/archive`;
export const SORT_NOTICE_OF_WORK_DOCUMENTS = (now_document_guid) =>
  `/now-applications/${now_document_guid}/sort-documents`;
export const NOW_APPLICATION_PERMIT_TYPES = "/now-applications/application-permit-types";
export const IMPORT_NOTICE_OF_WORK_SUBMISSION_DOCUMENTS_JOB = (applicationGuid) =>
  `/import-now-submission-documents?now_application_guid=${applicationGuid}&most_recent_only=true`;
export const NOTICE_OF_WORK_APPLICATION_DELAY = (applicationGuid, delayGuid?) =>
  delayGuid
    ? `/now-applications/${applicationGuid}/delays/${delayGuid}`
    : `/now-applications/${applicationGuid}/delays`;
export const NOTICE_OF_WORK_APPLICATION_TIER_HISTORY = (applicationGuid) =>
  `${NOTICE_OF_WORK_APPLICATION(applicationGuid)}/tier-history`;

// Temporary PIP data
export const PIP_CONSULTATION_AREA_DATA = `/now-applications/pip-consultation-area`;

// Notice of Work nation consultation
export const NOTICE_OF_WORK_APPLICATION_NATION = (applicationGuid, nationGuid?) =>
  nationGuid
    ? `${NOTICE_OF_WORK_APPLICATION(applicationGuid)}/nation/${nationGuid}`
    : `${NOTICE_OF_WORK_APPLICATION(applicationGuid)}/nation`;
export const NOTICE_OF_WORK_APPLICATION_NATION_EVENT = (applicationGuid, nationGuid) =>
  `${NOTICE_OF_WORK_APPLICATION(applicationGuid)}/nation/${nationGuid}/event`;

// Proponent Notice Of Work
export const PROPONENT_NOTICE_OF_WORK_APPLICATION_LIST = (mineGuid) =>
  `/mines/${mineGuid}/now-applications`;
export const PROPONENT_NOTICE_OF_WORK_APPLICATION = (nowApplicationGuid) =>
  `/now-applications/${nowApplicationGuid}/proponent`;

// Mine Party Appointments
// NOTE: pretty sure the file generating the TS error should actually be passing MPAGuid below
export const MINE_PARTY_APPOINTMENT_DOCUMENTS = (mineGuid, minePartyAppointmentGuid?) =>
  `/mines/${mineGuid}/party-appts/${minePartyAppointmentGuid}/documents`;

export const NRIS_DOCUMENT_TOKEN_GET_URL = (externalId, inspectionId, file_name) =>
  `/compliance/inspection/${inspectionId}/document/${externalId}/token?${queryString.stringify({
    file_name,
  })}`;
export const NRIS_DOCUMENT_FILE_GET_URL = (externalId, inspectionId, token) =>
  `/compliance/inspection/${inspectionId}/document/${externalId}?${queryString.stringify(token)}`;

export const MINE_BONDS = (mineGuid) => `/securities/bonds?mine_guid=${mineGuid}`;
export const BOND = (bondGuid) =>
  bondGuid ? `/securities/bonds/${bondGuid}` : "/securities/bonds";
export const BOND_TRANSFER = (bondGuid) => `/securities/bonds/${bondGuid}/transfer`;
export const BOND_DOCUMENTS = (mineGuid) => `/securities/${mineGuid}/bonds/documents`;
export const MINE_RECLAMATION_INVOICES = (mineGuid) =>
  `/securities/reclamation-invoices?mine_guid=${mineGuid}`;
export const RECLAMATION_INVOICE = (invoiceGuid) =>
  invoiceGuid
    ? `/securities/reclamation-invoices/${invoiceGuid}`
    : "/securities/reclamation-invoices";
export const RECLAMATION_INVOICE_DOCUMENTS = (mineGuid) =>
  `/securities/${mineGuid}/reclamation-invoices/documents`;

export const MINE_COMMENTS = (mineGuid) => `/mines/${mineGuid}/comments`;
export const MINE_COMMENT = (mineGuid, commentGuid) => `/mines/${mineGuid}/comments/${commentGuid}`;

// OrgBook
export const BC_REGISTRATION_SEARCH = (search_name) =>
  `/bc-registration/search?${queryString.stringify({ search_name })}`;
export const ORGBOOK_CREDENTIAL = (credentialId) =>
  `/bc-registration/orgbook/credential/${credentialId}`;

// Activities
export const ACTIVITIES = () => "/activities";
export const ACTIVITIES_MARK_AS_READ = () => "/activities/mark-as-read";

// Dams
export const DAMS = () => `/dams`;
export const DAM = (damGuid) => (damGuid ? `/dams/${damGuid}` : "/dams");

export const DOCUMENTS_COMPRESSION = (mineGuid) => `/mines/${mineGuid}/documents/zip`;
export const POLL_DOCUMENTS_COMPRESSION_PROGRESS = (taskId) => `/mines/documents/zip/${taskId}`;

// Regions
export const REGIONS_LIST = "/regions";

// App Help
export const APP_HELP = (helpKey: string, params?: { system?: string; help_guid?: string }) =>
  `/help/${helpKey}?${queryString.stringify(params)}`;

// User
export const USER_PROFILE = () => "/users/profile";
export const USER_SEARCH = (searchTerm: string) => `/users?search_term=${searchTerm}`;
