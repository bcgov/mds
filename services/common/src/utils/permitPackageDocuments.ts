import { isEmpty } from "lodash";
import { getLockedSystemNtrDoc } from "@mds/common/utils/helpers";
import { NOW_APPLICATION_FILE_REFERENCE, parseConditionText } from "@mds/common/utils/conditionTokenParser";
import { IPermitCondition } from "@mds/common/interfaces";

export interface PermitPackageDocumentRow {
  now_application_document_type_code?: string | null;
  now_application_document_sub_type_code?: string | null;
  now_application_document_xref_guid?: string;
  final_package_order?: number | null;
  is_final_package?: boolean;
  is_referral_package?: boolean;
  is_consultation_package?: boolean;
  is_system_generated?: boolean;
  deleted_ind?: boolean;
  create_timestamp?: string;
  preamble_title?: string;
  preamble_author?: string;
  preamble_date?: string | null;
  category?: string;
  description?: string;
  document_name?: string | null;
  permit_package_document_type_code?: "FIGURE" | "DOCUMENT";
  isLockedApplicationForm?: boolean;
  mine_document?: {
    mine_document_guid?: string | null;
    document_manager_guid?: string | null;
    document_name?: string | null;
    upload_date?: string | null;
  };
}

export interface PermitPackageNoticeOfWork {
  application_type_code?: string;
  documents: PermitPackageDocumentRow[];
  filtered_submission_documents?: PermitPackageDocumentRow[];
  locked_ntr_guid?: string | null;
}

export interface PermitPackageNowProgress {
  REV?: { end_date?: string | null };
}

export interface PermitPackageDraftPermitAmendment {
  has_permit_conditions?: boolean;
}

export interface PermitPackageDocumentSections {
  application: PermitPackageDocumentRow[];
  systemGenerated: PermitPackageDocumentRow[];
  government: PermitPackageDocumentRow[];
  excludedFromSections: PermitPackageDocumentRow[];
}


const APPLICATION_FILE_SUB_TYPES = ["AAF", "MDO", "SDO"];
const PERMIT_DOCUMENT_TYPES = ["PMT", "PMA"];
const REVIEW_DOCUMENT_SUB_TYPES = ["RDO", "CDO", "PDO"];

const TECHNICAL_REVIEW_NTR_DESCRIPTION =
  "This document was automatically created when Technical Review was completed.";

const LOCKED_ROW_BASE = {
  isLockedApplicationForm: true,
  now_application_document_type_code: null,
  is_final_package: true,
  is_referral_package: false,
  is_consultation_package: false,
};

const NA_ROW = {
  ...LOCKED_ROW_BASE,
  final_package_order: -1,
  now_application_document_xref_guid: "application-form-1.1", // synthetic key — no real NTR doc exists yet
  preamble_title: "N/A",
  preamble_author: "N/A",
  preamble_date: null,
  category: "N/A",
  description: "N/A",
  mine_document: {
    mine_document_guid: null,
    document_manager_guid: null,
    document_name: null,
    upload_date: null,
  },
};

/**
 * Determines the locked, system-generated "1.1" Notice of Work Application row for the permit package, if one applies for this application.
 * This is the single source of truth for that determination - NOWDocuments.js, FinalPermitDocuments.js, and the Condition Data Variable
 * picker all resolve it from here so behaviour can't drift between them.
 */
export const getNowApplicationDocument = (
  noticeOfWork: PermitPackageNoticeOfWork,
  progress: PermitPackageNowProgress
) => {
  const nullResult = { nowApplicationDocument: null, lockedNtrGuid: null };

  if (noticeOfWork.application_type_code !== "NOW") {
    return nullResult;
  }

  const hasSystemGeneratedNtr = (noticeOfWork.documents || []).some(
    (doc) => doc.now_application_document_type_code === "NTR" && doc.is_system_generated
  );
  if (!hasSystemGeneratedNtr) {
    return nullResult;
  }

  const technicalReviewEverCompleted =
    !!progress?.REV?.end_date ||
    (noticeOfWork.documents || []).some(
      (doc) =>
        doc.now_application_document_type_code === "NTR" &&
        doc.is_system_generated &&
        doc.description === TECHNICAL_REVIEW_NTR_DESCRIPTION
    );
  if (!technicalReviewEverCompleted) {
    return nullResult;
  }

  const latestNtr = getLockedSystemNtrDoc(noticeOfWork.documents, noticeOfWork.locked_ntr_guid);
  if (!latestNtr) {
    return { nowApplicationDocument: NA_ROW, lockedNtrGuid: null };
  }

  return {
    lockedNtrGuid: latestNtr.now_application_document_xref_guid,
    nowApplicationDocument: {
      ...latestNtr,
      ...LOCKED_ROW_BASE,
      preamble_title: latestNtr.preamble_title || "Notice of Work Application",
      preamble_author: latestNtr.preamble_author || "N/A",
      preamble_date: latestNtr.preamble_date ?? latestNtr.mine_document?.upload_date ?? null,
      category: "Notice of Work Form",
      description:
        "Latest version of the Notice of Work application. Always included and system-managed.",
    },
  };
};

/**
 * Sorts permit package documents into display order: the locked row (if any) always first, then by final_package_order.
 * Shared by the permit package document table and the Condition Data Variable picker so their orderings can't drift apart.
 */
export const comparePermitPackageDocuments = (
  a: PermitPackageDocumentRow,
  b: PermitPackageDocumentRow
): number => {
  if (a.isLockedApplicationForm && b.isLockedApplicationForm) return 0;
  if (a.isLockedApplicationForm) return -1;
  if (b.isLockedApplicationForm) return 1;
  return (a.final_package_order ?? 0) - (b.final_package_order ?? 0);
};

/**
 * Groups all Figures ahead of all Documents (a missing type counts as a Document).
 */
export const compareByTypeThenOrder = (
  a: PermitPackageDocumentRow,
  b: PermitPackageDocumentRow
): number => {
  const typeRank = (doc: PermitPackageDocumentRow) =>
    !doc.isLockedApplicationForm && doc.permit_package_document_type_code === "FIGURE" ? 0 : 1;

  const rankDiff = typeRank(a) - typeRank(b);
  if (rankDiff !== 0) return rankDiff;

  if (a.isLockedApplicationForm && b.isLockedApplicationForm) return 0;
  if (a.isLockedApplicationForm) return -1;
  if (b.isLockedApplicationForm) return 1;

  return (a.final_package_order ?? 0) - (b.final_package_order ?? 0);
};

/**
 * The "1.N" order label shown for a permit package document, matching the numbering rendered in NOWDocuments.js's sortable "Order" column.
 * The locked row (when present) always occupies "1.1"; when it's absent, numbering still starts at "1.2" to preserve that reserved slot.
 */
export const getPermitPackageOrderLabel = (
  index: number,
  hasLockedRow: boolean,
  isLocked: boolean
): string => (isLocked ? "1.1" : `1.${index + (hasLockedRow ? 1 : 2)}`);

/**
 * Returns every document that is part of the permit package, each annotated with its display
 * order label (e.g. "1.2" for a Document, "2" for a Figure) — matching what's actually shown in
 * NOWDocuments.js's Documents and Figures tables. This is the source of truth for permit package
 * ordering — NOWDocuments.js, FinalPermitDocuments.js, and the Condition Data Variable picker all
 * resolve labels from here, so the numbering can never drift between the document tables and an
 * inserted CDV reference.
 *
 * Figures and Documents are numbered as two independent sequences, not one combined list:
 * final_package_order is scoped per type (i.e., Figures and Documents have separate sequences).
 */
export const getOrderedPermitPackageDocuments = (
  noticeOfWork: PermitPackageNoticeOfWork,
  progress: PermitPackageNowProgress
) => {
  const { nowApplicationDocument, lockedNtrGuid } = getNowApplicationDocument(
    noticeOfWork,
    progress
  );

  const permitDocuments = (noticeOfWork.documents || []).filter(
    (doc) =>
      doc.is_final_package &&
      (!lockedNtrGuid || doc.now_application_document_xref_guid !== lockedNtrGuid)
  );

  const permitSubmissionDocuments = (noticeOfWork.filtered_submission_documents || []).filter(
    (doc) => doc.is_final_package
  );

  const nonLockedDocuments = [...permitDocuments, ...permitSubmissionDocuments];
  const isFigure = (doc: PermitPackageDocumentRow) => doc.permit_package_document_type_code === "FIGURE";

  const documentsGroup = [
    ...(nowApplicationDocument ? [nowApplicationDocument] : []),
    ...nonLockedDocuments.filter((doc) => !isFigure(doc)),
  ].sort(comparePermitPackageDocuments);

  const hasLockedRow = documentsGroup.some((doc) => doc.isLockedApplicationForm);

  const labelledDocuments = documentsGroup.map((doc, index) => ({
    ...doc,
    orderLabel: getPermitPackageOrderLabel(index, hasLockedRow, !!doc.isLockedApplicationForm),
  }));

  const labelledFigures = nonLockedDocuments
    .filter(isFigure)
    .sort(comparePermitPackageDocuments)
    .map((doc, index) => ({
      ...doc,
      orderLabel: String(index + 1),
    }));

  return [...labelledDocuments, ...labelledFigures];
};

export const isActiveSystemGeneratedNowDocument = (
  doc: PermitPackageDocumentRow,
  noticeOfWork: PermitPackageNoticeOfWork
): boolean =>
  !!noticeOfWork.locked_ntr_guid &&
  doc.now_application_document_xref_guid === noticeOfWork.locked_ntr_guid;

/**
 * What a condition stores to reference this file: NOW_APPLICATION_FILE_REFERENCE for the active system-generated Notice of Work Application
 * document, so the reference points to the latest system-generated Notice of Work Application when the NoW form is regenerated, and the file's own xref guid for every other file.
 */
export const getPermitPackageFileReferenceKey = (
  doc: PermitPackageDocumentRow,
  noticeOfWork: PermitPackageNoticeOfWork
): string =>
  isActiveSystemGeneratedNowDocument(doc, noticeOfWork)
    ? NOW_APPLICATION_FILE_REFERENCE
    : doc.now_application_document_xref_guid;

/**
 * The core-uploaded (non-submission) permit package documents tagged as the given Figure/Document type, each with its live display order label.
 * The active system-generated NoW document is always listed as a Document, even if it has no type.
 * This is the data source for the Condition Data Variable picker's "Permit Package Files" menu.
 */
export const getPermitPackageFilesByType = (
  noticeOfWork: PermitPackageNoticeOfWork,
  progress: PermitPackageNowProgress,
  permitPackageDocumentTypeCode: "FIGURE" | "DOCUMENT"
) =>
  getOrderedPermitPackageDocuments(noticeOfWork, progress).filter((doc) => {
    if (isActiveSystemGeneratedNowDocument(doc, noticeOfWork)) {
      return permitPackageDocumentTypeCode === "DOCUMENT";
    }
    return (
      !doc.isLockedApplicationForm &&
      doc.permit_package_document_type_code === permitPackageDocumentTypeCode &&
      doc.now_application_document_xref_guid
    );
  });

/**
 * True if any condition (including nested sub-conditions) contains a live {permit_package_file:<guid>} reference to this file.
 * Used to warn before removing a file from the permit package or deleting it, so a broken reference isn't created silently.
 */
export const isFileReferencedInConditions = (
  conditions: IPermitCondition[],
  guid: string
): boolean =>
  (conditions || []).some((condition) => {
    const referencedHere = parseConditionText(condition.condition || "").some(
      (token) => token.type === "permitPackageFile" && token.guid === guid
    );
    return referencedHere || isFileReferencedInConditions(condition.sub_conditions, guid);
  });

/**
 * A permit package file's title, falling back to its file name when it has no title (matches the backend's _ordered_permit_package_documents).
 */
export const getPermitPackageFileTitle = (doc: PermitPackageDocumentRow): string | undefined =>
  doc.preamble_title || doc.mine_document?.document_name || doc.document_name || undefined;

export interface PermitPackageFileReference {
  found: boolean;
  label?: string;
}

/**
 * Resolves a permit package file's live label from its xref guid, by guid, across both Figures and Documents:
 * "Figure N, Title" for a Figure, "Permit Document 1.N, Title" for a Document (or an untagged file).
 * Used by the Condition Data Variable picker's read view to render an inserted reference's current index/title.
 * Returns `found: false` when the guid no longer attaches any permit package file (e.g. it was soft-deleted or removed from the package).
 */
export const resolvePermitPackageFileReference = (
  // CRITICAL: This guid must stay attached to the same xref row for as long as any condition might reference it.
  // See the comment in now_application_document_xref.py for more details - if this is broken, the reference will be too. 
  guid: string,
  noticeOfWork: PermitPackageNoticeOfWork,
  progress: PermitPackageNowProgress
): PermitPackageFileReference => {
  // The locked "1.1" row will now only be referenced through NOW_APPLICATION_FILE_REFERENCE, not by its own guid.
  const isNowApplicationReference = guid === NOW_APPLICATION_FILE_REFERENCE;
  const match = getOrderedPermitPackageDocuments(noticeOfWork, progress).find((doc) =>
    isNowApplicationReference
      ? isActiveSystemGeneratedNowDocument(doc, noticeOfWork)
      : !doc.isLockedApplicationForm && doc.now_application_document_xref_guid === guid
  );

  if (!match) {
    return { found: false };
  }

  const prefix = match.permit_package_document_type_code === "FIGURE" ? "Figure" : "Permit Document";
  return { found: true, label: `${prefix} ${match.orderLabel}, ${getPermitPackageFileTitle(match)}` };
};

const PERMIT_PACKAGE_LABEL_TRUNCATION_MARKER = "[...]";

/**
 * Shortens a permit package file's "Reference, Title" label to about `max` characters, cutting only the title.
 * The reference ("Figure 1", "Permit Document 1.2") is never cut, and at least `minTitle` characters of the title stay visible even when the reference is long.
 */
export const truncatePermitPackageLabel = (
  reference: string,
  title: string,
  max = 40,
  minTitle = 15
): string => {
  const fullTitle = title ?? "";
  const label = `${reference}, ${fullTitle}`;
  const titleLength = Math.max(max - reference.length - 2, minTitle);
  if (label.length <= max || fullTitle.length <= titleLength) {
    return label;
  }

  const shortTitle = fullTitle.substring(0, titleLength).trimEnd();
  const shortLabel = `${reference}, ${shortTitle}${PERMIT_PACKAGE_LABEL_TRUNCATION_MARKER}`;
  // A label only just over the limit would get longer once the marker is added, so it's shown in full instead
  return shortLabel.length < label.length ? shortLabel : label;
};

export const isApplicationCoreDocument = (doc: PermitPackageDocumentRow): boolean =>
  APPLICATION_FILE_SUB_TYPES.includes(doc.now_application_document_sub_type_code);

export const isSystemGeneratedDocument = (doc: PermitPackageDocumentRow): boolean =>
  doc.now_application_document_sub_type_code === "AEF" && !isIssuedPermitDocument(doc);

/**
 * These aren't shown in any section of the Manage Documents tab, so the Create Final Application Package bulk modal leaves them out too.
 */
export const isIssuedPermitDocument = (doc: PermitPackageDocumentRow): boolean =>
  doc.now_application_document_sub_type_code === "AEF" &&
  PERMIT_DOCUMENT_TYPES.includes(doc.now_application_document_type_code) &&
  !doc.mine_document?.document_name?.includes("DRAFT");

/**
 * These aren't shown in the Government Documents section of the Manage Documents tab, so the Create Final Application Package bulk modal leaves them out too.
 */
export const isReviewDocument = (doc: PermitPackageDocumentRow): boolean =>
  REVIEW_DOCUMENT_SUB_TYPES.includes(doc.now_application_document_sub_type_code);

export const shouldShowSystemGeneratedSection = (
  noticeOfWork: PermitPackageNoticeOfWork,
  draftPermitAmendment: PermitPackageDraftPermitAmendment
): boolean => {
  if (noticeOfWork?.application_type_code === "NOW") return true;
  return isEmpty(draftPermitAmendment) || !!draftPermitAmendment.has_permit_conditions;
};

/**
 * Splits Core documents into the Create Final Application Package modal's sections so each document appears exactly once.
 * Government Documents also holds any document that doesn't fit another section, except Working Permit (PMT),
 * Working Permit for Amendment (PMA) documents without “DRAFT” in the file name, Referral, Consultation and Public Comment documents,
 * which are returned separately in `excludedFromSections` as they aren't shown in the modal.
 */
export const splitPermitPackageCoreDocuments = (
  documents: PermitPackageDocumentRow[],
  showSystemGenerated: boolean
): PermitPackageDocumentSections => {
  const allDocuments = documents || [];
  const excludedFromSections = allDocuments.filter(
    (doc) => isIssuedPermitDocument(doc) || isReviewDocument(doc)
  );
  const application = allDocuments.filter(isApplicationCoreDocument);
  const systemGenerated = showSystemGenerated ? allDocuments.filter(isSystemGeneratedDocument) : [];
  const government = allDocuments.filter(
    (doc) =>
      !application.includes(doc) &&
      !systemGenerated.includes(doc) &&
      !excludedFromSections.includes(doc)
  );

  return { application, systemGenerated, government, excludedFromSections };
};
