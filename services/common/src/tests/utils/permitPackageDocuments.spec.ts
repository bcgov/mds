import {
  compareByTypeThenOrder,
  getNowApplicationDocument,
  getOrderedPermitPackageDocuments,
  getPermitPackageFileReferenceKey,
  getPermitPackageFilesByType,
  getPermitPackageFileTitle,
  getPermitPackageOrderLabel,
  isApplicationCoreDocument,
  isActiveSystemGeneratedNowDocument,
  isFileReferencedInConditions,
  isIssuedPermitDocument,
  isReviewDocument,
  isSystemGeneratedDocument,
  resolvePermitPackageFileReference,
  shouldShowSystemGeneratedSection,
  splitPermitPackageCoreDocuments,
  truncatePermitPackageLabel,
} from "../../utils/permitPackageDocuments";
import { NOW_APPLICATION_FILE_REFERENCE } from "../../utils/conditionTokenParser";

const makeCoreDoc = (overrides = {}) => ({
  now_application_document_type_code: "GDO",
  now_application_document_xref_guid: `guid-${Math.random()}`,
  is_final_package: true,
  is_system_generated: false,
  final_package_order: 1,
  preamble_title: "A Document",
  permit_package_document_type_code: "DOCUMENT",
  mine_document: { document_name: "a.pdf", upload_date: "2025-01-01" },
  ...overrides,
});

const makeNtrDoc = (overrides = {}) => ({
  now_application_document_type_code: "NTR",
  now_application_document_xref_guid: "ntr-guid",
  is_final_package: true,
  is_system_generated: true,
  final_package_order: -1,
  description: "This document was automatically created when Technical Review was completed.",
  mine_document: { upload_date: "2025-01-01" },
  ...overrides,
});

describe("getPermitPackageOrderLabel", () => {
  it("always labels the locked row 1.1", () => {
    expect(getPermitPackageOrderLabel(5, true, true)).toBe("1.1");
    expect(getPermitPackageOrderLabel(0, false, true)).toBe("1.1");
  });

  it("offsets by 1 when a locked row is present", () => {
    expect(getPermitPackageOrderLabel(1, true, false)).toBe("1.2");
    expect(getPermitPackageOrderLabel(2, true, false)).toBe("1.3");
  });

  it("offsets by 2 when no locked row is present (reserves the 1.1 slot)", () => {
    expect(getPermitPackageOrderLabel(0, false, false)).toBe("1.2");
    expect(getPermitPackageOrderLabel(1, false, false)).toBe("1.3");
  });
});

describe("compareByTypeThenOrder", () => {
  const figure = (overrides = {}) => ({
    now_application_document_xref_guid: "fig",
    permit_package_document_type_code: "FIGURE",
    final_package_order: 1,
    ...overrides,
  });

  const document = (overrides = {}) => ({
    now_application_document_xref_guid: "doc",
    permit_package_document_type_code: "DOCUMENT",
    final_package_order: 1,
    ...overrides,
  });

  const sortedGuids = (rows) =>
    [...rows].sort(compareByTypeThenOrder).map((r) => r.now_application_document_xref_guid);

  it("sorts Figures ahead of Documents even when the Document has a lower final_package_order", () => {
    const rows = [
      document({ now_application_document_xref_guid: "doc", final_package_order: 1 }),
      figure({ now_application_document_xref_guid: "fig", final_package_order: 5 }),
    ];
    expect(sortedGuids(rows)).toEqual(["fig", "doc"]);
  });

  it("treats a missing permit_package_document_type_code as a Document", () => {
    const rows = [
      figure({ now_application_document_xref_guid: "fig", final_package_order: 2 }),
      {
        now_application_document_xref_guid: "untagged",
        permit_package_document_type_code: undefined,
        final_package_order: 1,
      },
    ];
    expect(sortedGuids(rows)).toEqual(["fig", "untagged"]);
  });

  it("orders Figures by final_package_order within the Figure group", () => {
    const rows = [
      figure({ now_application_document_xref_guid: "fig-b", final_package_order: 2 }),
      figure({ now_application_document_xref_guid: "fig-a", final_package_order: 1 }),
    ];
    expect(sortedGuids(rows)).toEqual(["fig-a", "fig-b"]);
  });

  it("orders Documents by final_package_order within the Document group", () => {
    const rows = [
      document({ now_application_document_xref_guid: "doc-b", final_package_order: 2 }),
      document({ now_application_document_xref_guid: "doc-a", final_package_order: 1 }),
    ];
    expect(sortedGuids(rows)).toEqual(["doc-a", "doc-b"]);
  });

  it("puts the locked '1.1' row first within the Document group, not ahead of the whole table", () => {
    const rows = [
      figure({ now_application_document_xref_guid: "fig", final_package_order: 1 }),
      document({ now_application_document_xref_guid: "doc", final_package_order: 1 }),
      {
        now_application_document_xref_guid: "locked",
        isLockedApplicationForm: true,
        final_package_order: 999,
      },
    ];
    expect(sortedGuids(rows)).toEqual(["fig", "locked", "doc"]);
  });
});

describe("getNowApplicationDocument", () => {
  it("returns nulls for non-NOW applications", () => {
    const result = getNowApplicationDocument({ application_type_code: "AMD", documents: [] }, {});
    expect(result).toEqual({ nowApplicationDocument: null, lockedNtrGuid: null });
  });

  it("returns nulls when there is no system-generated NTR document", () => {
    const result = getNowApplicationDocument(
      { application_type_code: "NOW", documents: [makeCoreDoc()] },
      {}
    );
    expect(result).toEqual({ nowApplicationDocument: null, lockedNtrGuid: null });
  });

  it("returns nulls when technical review has never been completed", () => {
    const ntr = makeNtrDoc({ description: "some other description" });
    const result = getNowApplicationDocument(
      { application_type_code: "NOW", documents: [ntr] },
      {}
    );
    expect(result).toEqual({ nowApplicationDocument: null, lockedNtrGuid: null });
  });

  it("returns the N/A placeholder row when review is complete but locked_ntr_guid isn't set yet", () => {
    const ntr = makeNtrDoc();
    const result = getNowApplicationDocument(
      { application_type_code: "NOW", documents: [ntr], locked_ntr_guid: null },
      {}
    );
    expect(result.lockedNtrGuid).toBeNull();
    expect(result.nowApplicationDocument.now_application_document_xref_guid).toBe(
      "application-form-1.1"
    );
    expect(result.nowApplicationDocument.isLockedApplicationForm).toBe(true);
  });

  it("returns the real locked NTR document when locked_ntr_guid is set", () => {
    const ntr = makeNtrDoc();
    const result = getNowApplicationDocument(
      { application_type_code: "NOW", documents: [ntr], locked_ntr_guid: "ntr-guid" },
      {}
    );
    expect(result.lockedNtrGuid).toBe("ntr-guid");
    expect(result.nowApplicationDocument.isLockedApplicationForm).toBe(true);
    expect(result.nowApplicationDocument.preamble_title).toBe("Notice of Work Application");
  });
});

describe("getOrderedPermitPackageDocuments", () => {
  it("labels documents 1.2, 1.3... when the locked row is present", () => {
    const ntr = makeNtrDoc();
    const docA = makeCoreDoc({ now_application_document_xref_guid: "a", final_package_order: 1 });
    const docB = makeCoreDoc({ now_application_document_xref_guid: "b", final_package_order: 2 });
    const noticeOfWork = {
      application_type_code: "NOW",
      documents: [ntr, docA, docB],
      locked_ntr_guid: "ntr-guid",
      filtered_submission_documents: [],
    };

    const result = getOrderedPermitPackageDocuments(noticeOfWork, {});
    expect(result.map((d) => [d.now_application_document_xref_guid, d.orderLabel])).toEqual([
      ["ntr-guid", "1.1"],
      ["a", "1.2"],
      ["b", "1.3"],
    ]);
  });

  it("interleaves submission documents into the same ordered sequence", () => {
    const docA = makeCoreDoc({ now_application_document_xref_guid: "a", final_package_order: 1 });
    const submissionDoc = { mine_document_guid: "sub-1", is_final_package: true, final_package_order: 2 };
    const docB = makeCoreDoc({ now_application_document_xref_guid: "b", final_package_order: 3 });
    const noticeOfWork = {
      application_type_code: "NOW",
      documents: [docA, docB],
      filtered_submission_documents: [submissionDoc],
    };

    const result = getOrderedPermitPackageDocuments(noticeOfWork, {});
    // no locked row present, so numbering starts at 1.2
    expect(result.map((d) => d.orderLabel)).toEqual(["1.2", "1.3", "1.4"]);
    expect(result[1].mine_document_guid).toBe("sub-1");
  });

  it("excludes documents not marked as part of the permit package", () => {
    const included = makeCoreDoc({ now_application_document_xref_guid: "in", final_package_order: 1 });
    const excluded = makeCoreDoc({
      now_application_document_xref_guid: "out",
      is_final_package: false,
    });
    const noticeOfWork = {
      application_type_code: "NOW",
      documents: [included, excluded],
      filtered_submission_documents: [],
    };

    const result = getOrderedPermitPackageDocuments(noticeOfWork, {});
    expect(result.map((d) => d.now_application_document_xref_guid)).toEqual(["in"]);
  });
});

describe("getPermitPackageFilesByType", () => {
  it("returns only core documents matching the requested type, with the locked row listed first as a Document", () => {
    const ntr = makeNtrDoc();
    const figure = makeCoreDoc({
      now_application_document_xref_guid: "fig-1",
      final_package_order: 1,
      permit_package_document_type_code: "FIGURE",
      preamble_title: "Site Map",
    });
    const document = makeCoreDoc({
      now_application_document_xref_guid: "doc-1",
      final_package_order: 2,
      permit_package_document_type_code: "DOCUMENT",
      preamble_title: "Application Form",
    });
    const noticeOfWork = {
      application_type_code: "NOW",
      documents: [ntr, figure, document],
      locked_ntr_guid: "ntr-guid",
      filtered_submission_documents: [],
    };

    const figures = getPermitPackageFilesByType(noticeOfWork, {}, "FIGURE");
    expect(figures).toHaveLength(1);
    expect(figures[0]).toMatchObject({
      now_application_document_xref_guid: "fig-1",
      orderLabel: "1",
      preamble_title: "Site Map",
    });

    const documents = getPermitPackageFilesByType(noticeOfWork, {}, "DOCUMENT");
    expect(documents).toHaveLength(2);
    expect(documents[0]).toMatchObject({
      now_application_document_xref_guid: "ntr-guid",
      orderLabel: "1.1",
      isLockedApplicationForm: true,
    });
    expect(documents[1]).toMatchObject({
      now_application_document_xref_guid: "doc-1",
      orderLabel: "1.2",
      preamble_title: "Application Form",
    });
  });

  it("lists the original NoW document as a Document before Technical Review, even when it has no type", () => {
    const original = makeNtrDoc({
      now_application_document_xref_guid: "original-guid",
      description: "This document was automatically created when Verification was completed.",
      preamble_title: "Notice of Work Application",
      permit_package_document_type_code: null,
    });
    const document = makeCoreDoc({ now_application_document_xref_guid: "doc-1", final_package_order: 1 });
    const noticeOfWork = {
      application_type_code: "NOW",
      documents: [original, document],
      locked_ntr_guid: "original-guid",
      filtered_submission_documents: [],
    };

    const documents = getPermitPackageFilesByType(noticeOfWork, {}, "DOCUMENT");
    expect(documents.map((d) => [d.now_application_document_xref_guid, d.orderLabel])).toEqual([
      ["original-guid", "1.2"],
      ["doc-1", "1.3"],
    ]);
    expect(getPermitPackageFilesByType(noticeOfWork, {}, "FIGURE")).toEqual([]);
  });

  it("lists an older system-generated NoW document added back to the package as a normal file", () => {
    const latest = makeNtrDoc();
    const readded = makeNtrDoc({
      now_application_document_xref_guid: "older-ntr-guid",
      final_package_order: 1,
      preamble_title: "Original Notice of Work Application",
      permit_package_document_type_code: "DOCUMENT",
    });
    const noticeOfWork = {
      application_type_code: "NOW",
      documents: [latest, readded],
      locked_ntr_guid: "ntr-guid",
      filtered_submission_documents: [],
    };

    const documents = getPermitPackageFilesByType(noticeOfWork, {}, "DOCUMENT");
    expect(documents.map((d) => [d.now_application_document_xref_guid, d.orderLabel])).toEqual([
      ["ntr-guid", "1.1"],
      ["older-ntr-guid", "1.2"],
    ]);
    expect(documents.map((d) => getPermitPackageFileReferenceKey(d, noticeOfWork))).toEqual([
      NOW_APPLICATION_FILE_REFERENCE,
      "older-ntr-guid",
    ]);
  });

  it("numbers Figures and Documents independently even when they share the same final_package_order", () => {
    const figureA = makeCoreDoc({
      now_application_document_xref_guid: "fig-a",
      final_package_order: 0,
      permit_package_document_type_code: "FIGURE",
      preamble_title: "Site Map",
    });
    const figureB = makeCoreDoc({
      now_application_document_xref_guid: "fig-b",
      final_package_order: 1,
      permit_package_document_type_code: "FIGURE",
      preamble_title: "Wildlife Management Plan",
    });
    const documentA = makeCoreDoc({
      now_application_document_xref_guid: "doc-a",
      final_package_order: 0,
      permit_package_document_type_code: "DOCUMENT",
      preamble_title: "Application Form",
    });
    const noticeOfWork = {
      application_type_code: "AMD",
      documents: [figureA, documentA, figureB],
      filtered_submission_documents: [],
    };

    const figures = getPermitPackageFilesByType(noticeOfWork, {}, "FIGURE");
    expect(figures.map((f) => [f.now_application_document_xref_guid, f.orderLabel])).toEqual([
      ["fig-a", "1"],
      ["fig-b", "2"],
    ]);

    const documents = getPermitPackageFilesByType(noticeOfWork, {}, "DOCUMENT");
    // No locked row (application_type_code isn't "NOW"), so Document numbering starts at "1.2",
    // unaffected by there being two Figures ahead of it in insertion order.
    expect(documents.map((d) => [d.now_application_document_xref_guid, d.orderLabel])).toEqual([
      ["doc-a", "1.2"],
    ]);
  });

  it("excludes submission documents even if they were somehow tagged with a type code", () => {
    const submissionDoc = {
      mine_document_guid: "sub-1",
      is_final_package: true,
      final_package_order: 1,
      permit_package_document_type_code: "FIGURE",
    };
    const noticeOfWork = {
      application_type_code: "NOW",
      documents: [],
      filtered_submission_documents: [submissionDoc],
    };

    expect(getPermitPackageFilesByType(noticeOfWork, {}, "FIGURE")).toEqual([]);
  });
});

describe("resolvePermitPackageFileReference", () => {
  it("resolves a figure's live index and title", () => {
    const ntr = makeNtrDoc();
    const figure = makeCoreDoc({
      now_application_document_xref_guid: "fig-1",
      final_package_order: 1,
      permit_package_document_type_code: "FIGURE",
      preamble_title: "Site Map",
    });
    const noticeOfWork = {
      application_type_code: "NOW",
      documents: [ntr, figure],
      locked_ntr_guid: "ntr-guid",
      filtered_submission_documents: [],
    };

    expect(resolvePermitPackageFileReference("fig-1", noticeOfWork, {})).toEqual({
      found: true,
      label: "Figure 1, Site Map",
    });
  });

  it("resolves a document's live index and title", () => {
    const document = makeCoreDoc({
      now_application_document_xref_guid: "doc-1",
      final_package_order: 1,
      permit_package_document_type_code: "DOCUMENT",
      preamble_title: "Application Form",
    });
    const noticeOfWork = {
      application_type_code: "NOW",
      documents: [document],
      filtered_submission_documents: [],
    };

    expect(resolvePermitPackageFileReference("doc-1", noticeOfWork, {})).toEqual({
      found: true,
      label: "Permit Document 1.2, Application Form",
    });
  });

  it("prefixes an untagged file as a Permit Document", () => {
    const document = makeCoreDoc({
      now_application_document_xref_guid: "doc-1",
      final_package_order: 1,
      permit_package_document_type_code: undefined,
      preamble_title: "Legacy File",
    });
    const noticeOfWork = {
      application_type_code: "NOW",
      documents: [document],
      filtered_submission_documents: [],
    };

    expect(resolvePermitPackageFileReference("doc-1", noticeOfWork, {})).toEqual({
      found: true,
      label: "Permit Document 1.2, Legacy File",
    });
  });

  it("returns found: false for a guid that no longer matches any permit package file", () => {
    const document = makeCoreDoc({
      now_application_document_xref_guid: "doc-1",
      final_package_order: 1,
    });
    const noticeOfWork = {
      application_type_code: "NOW",
      documents: [document],
      filtered_submission_documents: [],
    };

    expect(resolvePermitPackageFileReference("deleted-guid", noticeOfWork, {})).toEqual({
      found: false,
    });
  });

  it("does not resolve the locked application-form row itself as a reference", () => {
    const ntr = makeNtrDoc();
    const noticeOfWork = {
      application_type_code: "NOW",
      documents: [ntr],
      locked_ntr_guid: "ntr-guid",
      filtered_submission_documents: [],
    };

    expect(resolvePermitPackageFileReference("ntr-guid", noticeOfWork, {})).toEqual({
      found: false,
    });
  });

  it("falls back to the file name when a file has no title", () => {
    const document = makeCoreDoc({
      now_application_document_xref_guid: "doc-1",
      preamble_title: undefined,
      mine_document: { document_name: "untitled.pdf" },
    });
    const noticeOfWork = {
      application_type_code: "NOW",
      documents: [document],
      filtered_submission_documents: [],
    };

    expect(resolvePermitPackageFileReference("doc-1", noticeOfWork, {})).toEqual({
      found: true,
      label: "Permit Document 1.2, untitled.pdf",
    });
  });
});

describe("isActiveSystemGeneratedNowDocument", () => {
  it("is true only for the document matching locked_ntr_guid", () => {
    const noticeOfWork = { documents: [], locked_ntr_guid: "ntr-guid" };

    expect(isActiveSystemGeneratedNowDocument(makeNtrDoc(), noticeOfWork)).toBe(true);
    expect(
      isActiveSystemGeneratedNowDocument(makeNtrDoc({ now_application_document_xref_guid: "other" }), noticeOfWork)
    ).toBe(false);
  });

  it("is false for every document when there's no current NoW document", () => {
    expect(
      isActiveSystemGeneratedNowDocument(makeNtrDoc(), { documents: [], locked_ntr_guid: null })
    ).toBe(false);
    expect(
      isActiveSystemGeneratedNowDocument(
        { now_application_document_xref_guid: undefined },
        { documents: [], locked_ntr_guid: undefined }
      )
    ).toBe(false);
  });
});

describe("getPermitPackageFileReferenceKey", () => {
  it("references the current NoW document with NOW_APPLICATION_FILE_REFERENCE and every other file by guid", () => {
    const noticeOfWork = { documents: [], locked_ntr_guid: "ntr-guid" };

    expect(getPermitPackageFileReferenceKey(makeNtrDoc(), noticeOfWork)).toBe(
      NOW_APPLICATION_FILE_REFERENCE
    );
    expect(
      getPermitPackageFileReferenceKey(makeCoreDoc({ now_application_document_xref_guid: "doc-1" }), noticeOfWork)
    ).toBe("doc-1");
  });
});

describe("resolvePermitPackageFileReference with NOW_APPLICATION_FILE_REFERENCE", () => {
  it("resolves to the locked 1.1 row after Technical Review", () => {
    const noticeOfWork = {
      application_type_code: "NOW",
      documents: [makeNtrDoc(), makeCoreDoc({ final_package_order: 1 })],
      locked_ntr_guid: "ntr-guid",
      filtered_submission_documents: [],
    };

    expect(resolvePermitPackageFileReference(NOW_APPLICATION_FILE_REFERENCE, noticeOfWork, {})).toEqual({
      found: true,
      label: "Permit Document 1.1, Notice of Work Application",
    });
  });

  it("resolves to the original NoW document before Technical Review", () => {
    const original = makeNtrDoc({
      now_application_document_xref_guid: "original-guid",
      description: "This document was automatically created when Verification was completed.",
      preamble_title: "Notice of Work Application",
    });
    const noticeOfWork = {
      application_type_code: "NOW",
      documents: [original],
      locked_ntr_guid: "original-guid",
      filtered_submission_documents: [],
    };

    expect(resolvePermitPackageFileReference(NOW_APPLICATION_FILE_REFERENCE, noticeOfWork, {})).toEqual({
      found: true,
      label: "Permit Document 1.2, Notice of Work Application",
    });
  });

  it("follows the newest NoW document when the form is regenerated", () => {
    const previous = makeNtrDoc({ is_final_package: false, final_package_order: null });
    const latest = makeNtrDoc({
      now_application_document_xref_guid: "new-ntr-guid",
      preamble_title: "Notice of Work Application (updated)",
    });
    const noticeOfWork = {
      application_type_code: "NOW",
      documents: [previous, latest],
      locked_ntr_guid: "new-ntr-guid",
      filtered_submission_documents: [],
    };

    expect(resolvePermitPackageFileReference(NOW_APPLICATION_FILE_REFERENCE, noticeOfWork, {})).toEqual({
      found: true,
      label: "Permit Document 1.1, Notice of Work Application (updated)",
    });
    // A guid reference to the previous document is broken, which is what NOW_APPLICATION_FILE_REFERENCE avoids
    expect(resolvePermitPackageFileReference("ntr-guid", noticeOfWork, {})).toEqual({ found: false });
  });

  it("returns found: false when there's no current NoW document", () => {
    const noticeOfWork = {
      application_type_code: "NOW",
      documents: [makeCoreDoc()],
      locked_ntr_guid: null,
      filtered_submission_documents: [],
    };

    expect(resolvePermitPackageFileReference(NOW_APPLICATION_FILE_REFERENCE, noticeOfWork, {})).toEqual({
      found: false,
    });
  });
});

describe("getPermitPackageFileTitle", () => {
  it("uses the title when there is one", () => {
    expect(getPermitPackageFileTitle(makeCoreDoc({ preamble_title: "Site Map" }))).toBe("Site Map");
  });

  it("falls back to a Core file's document name", () => {
    expect(
      getPermitPackageFileTitle(
        makeCoreDoc({ preamble_title: "", mine_document: { document_name: "core.pdf" } })
      )
    ).toBe("core.pdf");
  });

  it("falls back to an imported file's document name", () => {
    expect(getPermitPackageFileTitle({ preamble_title: undefined, document_name: "imported.pdf" })).toBe(
      "imported.pdf"
    );
  });
});

describe("isFileReferencedInConditions", () => {
  const conditionReferencing = (guid: string, overrides = {}) => ({
    condition: `See {permit_package_file:${guid}} for details.`,
    sub_conditions: [],
    ...overrides,
  });

  it("returns true when a top-level condition references the guid", () => {
    const conditions = [conditionReferencing("file-guid-1")];
    expect(isFileReferencedInConditions(conditions as any, "file-guid-1")).toBe(true);
  });

  it("returns true when only a nested sub-condition references the guid", () => {
    const conditions = [
      {
        condition: "No reference in this top-level condition.",
        sub_conditions: [conditionReferencing("file-guid-1")],
      },
    ];
    expect(isFileReferencedInConditions(conditions as any, "file-guid-1")).toBe(true);
  });

  it("returns false when no condition references the guid", () => {
    const conditions = [conditionReferencing("some-other-guid")];
    expect(isFileReferencedInConditions(conditions as any, "file-guid-1")).toBe(false);
  });

  it("returns false for an empty conditions list", () => {
    expect(isFileReferencedInConditions([], "file-guid-1")).toBe(false);
  });

  it("returns false when conditions is undefined", () => {
    expect(isFileReferencedInConditions(undefined as any, "file-guid-1")).toBe(false);
  });

  it("does not false-positive when the guid is only a prefix of the referenced guid", () => {
    const conditions = [conditionReferencing("file-guid-1-extra")];
    expect(isFileReferencedInConditions(conditions as any, "file-guid-1")).toBe(false);
  });

  it("ignores plain {variable} tokens that aren't permit package file references", () => {
    const conditions = [{ condition: "{mine_name} has no file reference.", sub_conditions: [] }];
    expect(isFileReferencedInConditions(conditions as any, "file-guid-1")).toBe(false);
  });
});

const makeSectionDoc = (
  xrefGuid: string,
  subTypeCode: string | null,
  typeCode: string,
  documentName = "file.pdf"
) => ({
  now_application_document_xref_guid: xrefGuid,
  now_application_document_sub_type_code: subTypeCode,
  now_application_document_type_code: typeCode,
  mine_document: { mine_document_guid: `mine-${xrefGuid}`, document_name: documentName },
});

const sectionGuids = (docs) => docs.map((doc) => doc.now_application_document_xref_guid);

describe("shouldShowSystemGeneratedSection", () => {
  it("is always true for Notice of Work applications", () => {
    expect(
      shouldShowSystemGeneratedSection(
        { application_type_code: "NOW", documents: [] },
        { has_permit_conditions: false }
      )
    ).toBe(true);
  });

  it("follows the permit conditions flow for other applications", () => {
    const amendment = { application_type_code: "ADA", documents: [] };
    expect(shouldShowSystemGeneratedSection(amendment, { has_permit_conditions: true })).toBe(true);
    expect(shouldShowSystemGeneratedSection(amendment, { has_permit_conditions: false })).toBe(
      false
    );
  });

  it("assumes the permit conditions flow when there is no draft permit amendment", () => {
    const amendment = { application_type_code: "ADA", documents: [] };
    expect(shouldShowSystemGeneratedSection(amendment, null)).toBe(true);
    expect(shouldShowSystemGeneratedSection(amendment, {})).toBe(true);
  });
});

describe("splitPermitPackageCoreDocuments", () => {
  const documents = [
    makeSectionDoc("annual-summary", "AAF", "ANS"),
    makeSectionDoc("location-map", "MDO", "LMA"),
    makeSectionDoc("bond-calculator", "SDO", "SCD"),
    makeSectionDoc("status-report", "GDO", "SRE"),
    makeSectionDoc("ntr", "AEF", "NTR", "form.pdf"),
    makeSectionDoc("draft-permit", "AEF", "PMT", "DRAFT-permit.pdf"),
    makeSectionDoc("issued-permit", "AEF", "PMT", "permit.pdf"),
    makeSectionDoc("referral", "RDO", "BRR"),
    makeSectionDoc("consultation", "CDO", "CRS"),
    makeSectionDoc("public-comment", "PDO", "PCC"),
    makeSectionDoc("uncategorised", null, "XXX"),
  ];

  it("puts each document into exactly one section when the System-generated section is shown", () => {
    const sections = splitPermitPackageCoreDocuments(documents, true);

    expect(sectionGuids(sections.application)).toEqual([
      "annual-summary",
      "location-map",
      "bond-calculator",
    ]);
    expect(sectionGuids(sections.systemGenerated)).toEqual(["ntr", "draft-permit"]);
    expect(sectionGuids(sections.government)).toEqual(["status-report", "uncategorised"]);
    expect(sectionGuids(sections.excludedFromSections)).toEqual([
      "issued-permit",
      "referral",
      "consultation",
      "public-comment",
    ]);

    const allGuids = [
      ...sections.application,
      ...sections.systemGenerated,
      ...sections.government,
      ...sections.excludedFromSections,
    ].map((doc) => doc.now_application_document_xref_guid);
    expect(allGuids).toHaveLength(documents.length);
    expect(new Set(allGuids).size).toBe(documents.length);
  });
});

describe("truncatePermitPackageLabel", () => {
  it("shows a label of up to 40 characters in full", () => {
    expect(truncatePermitPackageLabel("Figure 1", "Government Figure A")).toBe(
      "Figure 1, Government Figure A"
    );
  });

  it("shows a label just over the limit in full when shortening wouldn't make it shorter", () => {
    // 45 characters: cutting it would also give 45 once "[...]" is added
    expect(truncatePermitPackageLabel("Figure 1", "A".repeat(35))).toBe(`Figure 1, ${"A".repeat(35)}`);
    expect(truncatePermitPackageLabel("Permit Document 1.4", "Application Document")).toBe(
      "Permit Document 1.4, Application Document"
    );
  });

  it("cuts a label once shortening makes it shorter", () => {
    // 46 characters becomes 45
    expect(truncatePermitPackageLabel("Figure 1", "A".repeat(36))).toBe(
      `Figure 1, ${"A".repeat(30)}[...]`
    );
  });

  it("cuts only the title of a long label, keeping the whole reference", () => {
    expect(
      truncatePermitPackageLabel(
        "Figure 2",
        "Application Figure (Wildlife Management Plan) showing seasonal caribou migration corridors"
      )
    ).toBe("Figure 2, Application Figure (Wildlife M[...]");
    expect(
      truncatePermitPackageLabel("Permit Document 1.3", "Application Doc (Annual Summary)")
    ).toBe("Permit Document 1.3, Application Doc (An[...]");
  });

  it("keeps at least 15 characters of the title when the reference is long", () => {
    const reference = "Permit Document 1.12 With An Unusually Long Reference";

    expect(truncatePermitPackageLabel(reference, "Reclamation and Closure Plan")).toBe(
      `${reference}, Reclamation and[...]`
    );
  });

  it("leaves the title whole when it already fits within the minimum", () => {
    const reference = "Permit Document 1.12 With An Unusually Long Reference";

    expect(truncatePermitPackageLabel(reference, "Site Plan")).toBe(`${reference}, Site Plan`);
  });

  it("does not split on dots in the reference or a file name used as the title", () => {
    expect(
      truncatePermitPackageLabel(
        "Permit Document 1.4",
        "Application_Document_Supporting_Technical_Assessment_Rev3_FINAL.pdf"
      )
    ).toBe("Permit Document 1.4, Application_Documen[...]");
  });
});
