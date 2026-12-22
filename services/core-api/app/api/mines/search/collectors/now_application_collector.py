from app.api.mines.documents.models.mine_document import MineDocument
from app.api.mines.search.collectors.base import (
    is_indexable_document,
    now_application_xrefs,
    to_manifest_item,
)


def _is_package_document(xref) -> bool:
    return bool(
        getattr(xref, "permit_package_document_type_code", None)
        or getattr(xref, "is_final_package", False)
        or getattr(xref, "is_referral_package", False)
        or getattr(xref, "is_consultation_package", False)
    )


class _NowApplicationDocumentCollector:
    package_documents = False

    @classmethod
    def collect(cls, mine_guid: str, now_application_guid: str | None = None) -> list:
        manifest = []
        for document in MineDocument.find_by_mine_guid(mine_guid):
            xref = next(
                (
                    candidate
                    for candidate in now_application_xrefs(document)
                    if not getattr(candidate, "deleted_ind", False)
                    and _is_package_document(candidate) == cls.package_documents
                ),
                None,
            )
            if not xref or not is_indexable_document(
                document.document_name,
                document.document_manager_guid,
                deleted_ind=document.deleted_ind,
                mine_document_bundle_id=document.mine_document_bundle_id,
            ):
                continue

            now_application = getattr(xref, "now_application", None)
            application_guid = getattr(now_application, "now_application_guid", None)
            if now_application_guid and str(application_guid) != str(now_application_guid):
                continue
            source_guid = application_guid or getattr(document, "mine_document_guid", None)
            source_type = cls.source_type
            manifest.append(
                to_manifest_item(
                    mine_guid=mine_guid,
                    source_type=source_type,
                    source_guid=source_guid,
                    document_manager_guid=document.document_manager_guid,
                    document_name=document.document_name,
                    document_type=source_type,
                    submitted_date=document.upload_date,
                    now_application_guid=application_guid,
                )
            )
        return manifest


class NowApplicationCollector(_NowApplicationDocumentCollector):
    source_type = "now_application"


class PermitPackageCollector(_NowApplicationDocumentCollector):
    source_type = "permit_package"
    package_documents = True
