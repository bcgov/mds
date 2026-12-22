from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

from app.api.mines.documents.models.mine_document import MineDocument
from app.api.mines.search.collectors.now_application_collector import (
    NowApplicationCollector,
    PermitPackageCollector,
)


MINE_GUID = "3978b722-0416-4f3d-b8c1-f587f77a90e3"


def make_document(name, xref):
    return SimpleNamespace(
        document_name=name,
        document_manager_guid=f"{name}-manager-guid",
        document_class="mine_document",
        mine_document_bundle_id=None,
        deleted_ind=False,
        mine_document_guid=f"{name}-guid",
        upload_date=date(2026, 1, 2),
        now_application_document_xref=xref,
        now_application_document_identity_xref=None,
    )


def test_collect_separates_application_and_package_documents():
    application = make_document(
        "application.pdf",
        SimpleNamespace(
            deleted_ind=False,
            now_application=SimpleNamespace(now_application_guid="application-guid"),
            permit_package_document_type_code=None,
            is_final_package=False,
            is_referral_package=False,
            is_consultation_package=False,
        ),
    )
    package = make_document(
        "package.pdf",
        SimpleNamespace(
            deleted_ind=False,
            now_application=SimpleNamespace(now_application_guid="application-guid"),
            permit_package_document_type_code="REF",
            is_final_package=False,
            is_referral_package=True,
            is_consultation_package=False,
        ),
    )
    deleted = make_document(
        "deleted.pdf",
        SimpleNamespace(deleted_ind=True, permit_package_document_type_code=None),
    )

    with patch.object(
        MineDocument, "find_by_mine_guid", return_value=[application, package, deleted]
    ):
        application_manifest = NowApplicationCollector.collect(MINE_GUID)
        package_manifest = PermitPackageCollector.collect(MINE_GUID)

    assert [item["document_name"] for item in application_manifest] == ["application.pdf"]
    assert application_manifest[0]["source_type"] == "now_application"
    assert application_manifest[0]["source_guid"] == "application-guid"
    assert [item["document_name"] for item in package_manifest] == ["package.pdf"]
    assert package_manifest[0]["source_type"] == "permit_package"
