from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app.api.mines.documents.models.mine_document import MineDocument
from app.api.mines.search.collectors.mine_document_collector import (
    MineDocumentCollector,
)
from app.api.mines.search.collectors.registry import get_file_collector
from app.api.mines.search.collectors.permit_amendment_collector import (
    PermitAmendmentCollector,
)
from app.api.mines.search.collectors.now_application_collector import (
    NowApplicationCollector,
    PermitPackageCollector,
)
from app.api.mines.search.collectors.related_collectors import (
    ExplosivesPermitCollector,
    IncidentCollector,
    NoticeOfDepartureCollector,
    ProjectCollector,
    ReportSubmissionCollector,
)


MINE_GUID = "3978b722-0416-4f3d-b8c1-f587f77a90e3"


def make_document(
    *,
    document_manager_guid="document-manager-guid",
    document_name="permit.pdf",
    mine_document_bundle_id=None,
    deleted_ind=False,
    document_class="mine_document",
    upload_date=date(2026, 1, 2),
    now_application_document_xref=None,
):
    return SimpleNamespace(
        document_manager_guid=document_manager_guid,
        document_name=document_name,
        document_class=document_class,
        mine_document_bundle_id=mine_document_bundle_id,
        deleted_ind=deleted_ind,
        now_application_document_xref=now_application_document_xref,
        mine_document_guid="mine-document-guid",
        upload_date=upload_date,
    )


def test_collect_returns_manifest_with_mine_scope():
    document = make_document()
    with patch.object(MineDocument, "find_by_mine_guid", return_value=[document]) as find:
        manifest = MineDocumentCollector.collect(MINE_GUID)

    find.assert_called_once_with(MINE_GUID)
    assert manifest == [
        {
            "document_manager_guid": "document-manager-guid",
            "document_name": "permit.pdf",
            "document_type": "mine_document",
            "mine_guid": MINE_GUID,
            "source_type": "mine_document",
            "source_guid": "mine-document-guid",
            "source_label": "permit.pdf",
            "submitted_date": "2026-01-02",
        }
    ]


def test_collect_excludes_unavailable_and_spatial_documents():
    documents = [
        make_document(deleted_ind=True),
        make_document(document_manager_guid=None),
        make_document(
            document_name="application-document.pdf",
            now_application_document_xref=SimpleNamespace(deleted_ind=True),
        ),
        make_document(document_name="boundary.KML"),
        make_document(
            document_name="spatial-bundle.zip",
            mine_document_bundle_id=42,
        ),
        make_document(document_name="ordinary.pdf"),
    ]
    with patch.object(MineDocument, "find_by_mine_guid", return_value=documents):
        manifest = MineDocumentCollector.collect(MINE_GUID)

    assert [item["document_name"] for item in manifest] == ["ordinary.pdf"]


def test_collect_uses_fallback_metadata_for_incomplete_documents():
    document = make_document(document_class=None, upload_date=None)
    with patch.object(MineDocument, "find_by_mine_guid", return_value=[document]):
        manifest = MineDocumentCollector.collect(MINE_GUID)

    assert manifest[0]["document_type"] == "mine_document"
    assert manifest[0]["submitted_date"] is None


@pytest.mark.parametrize(
    "extension",
    [".shp", ".shx", ".dbf", ".prj", ".kml", ".kmz", ".gdb", ".gpx", ".geojson"],
)
def test_collect_excludes_spatial_file_extensions(extension):
    document = make_document(document_name=f"map{extension.upper()}")
    with patch.object(MineDocument, "find_by_mine_guid", return_value=[document]):
        manifest = MineDocumentCollector.collect(MINE_GUID)

    assert manifest == []


def test_file_collector_registry_resolves_generic_mine_documents():
    assert get_file_collector("mine_document") is MineDocumentCollector
    assert get_file_collector("permit_amendment") is PermitAmendmentCollector
    assert get_file_collector("now_application") is NowApplicationCollector
    assert get_file_collector("permit_package") is PermitPackageCollector
    assert get_file_collector("report_submission") is ReportSubmissionCollector
    assert get_file_collector("incident") is IncidentCollector
    assert get_file_collector("explosives_permit") is ExplosivesPermitCollector
    assert get_file_collector("notice_of_departure") is NoticeOfDepartureCollector
    assert get_file_collector("project") is ProjectCollector
    assert get_file_collector("unknown_source") is None
