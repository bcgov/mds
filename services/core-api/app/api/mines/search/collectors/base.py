SPATIAL_EXTENSIONS = {
    ".shp",
    ".shx",
    ".dbf",
    ".prj",
    ".kml",
    ".kmz",
    ".gdb",
    ".gpx",
    ".geojson",
}


def is_indexable_document(
    document_name: str | None,
    document_manager_guid,
    *,
    deleted_ind: bool = False,
    mine_document_bundle_id=None,
) -> bool:
    if deleted_ind or not document_manager_guid or mine_document_bundle_id is not None:
        return False

    name = document_name or ""
    return not any(name.lower().endswith(extension) for extension in SPATIAL_EXTENSIONS)


def to_manifest_item(
    *,
    mine_guid,
    source_type: str,
    source_guid,
    document_manager_guid,
    document_name: str,
    document_type: str,
    submitted_date=None,
    now_application_guid=None,
) -> dict:
    item = {
        "document_manager_guid": str(document_manager_guid),
        "document_name": document_name,
        "document_type": document_type,
        "mine_guid": str(mine_guid),
        "source_type": source_type,
        "source_guid": str(source_guid),
        "source_label": document_name,
        "submitted_date": submitted_date.isoformat() if submitted_date else None,
    }
    if now_application_guid:
        item["now_application_guid"] = str(now_application_guid)
    return item


def now_application_xrefs(document):
    return [
        xref
        for xref in (
            getattr(document, "now_application_document_xref", None),
            getattr(document, "now_application_document_identity_xref", None),
        )
        if xref
    ]


def project_xrefs(document):
    return [
        xref
        for xref in (
            getattr(document, "major_mine_application_document_xref", None),
            getattr(document, "project_summary_document_xref", None),
            getattr(document, "project_decision_package_document_xref", None),
            getattr(document, "information_requirements_table_document_xref", None),
        )
        if xref
    ]
