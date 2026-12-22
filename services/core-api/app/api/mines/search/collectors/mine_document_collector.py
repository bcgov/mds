from app.api.mines.documents.models.mine_document import MineDocument
from app.api.mines.search.collectors.base import (
    is_indexable_document,
    now_application_xrefs,
    project_xrefs,
    to_manifest_item,
)


class MineDocumentCollector:
    source_type = "mine_document"

    @staticmethod
    def collect(mine_guid: str) -> list:
        documents = []
        for mine_document in MineDocument.find_by_mine_guid(mine_guid):
            if now_application_xrefs(mine_document) or project_xrefs(mine_document):
                continue

            name = mine_document.document_name or ""
            if not is_indexable_document(
                name,
                mine_document.document_manager_guid,
                deleted_ind=mine_document.deleted_ind,
                mine_document_bundle_id=mine_document.mine_document_bundle_id,
            ):
                continue

            documents.append(
                to_manifest_item(
                    mine_guid=mine_guid,
                    source_type=MineDocumentCollector.source_type,
                    source_guid=mine_document.mine_document_guid,
                    document_manager_guid=mine_document.document_manager_guid,
                    document_name=name,
                    document_type=mine_document.document_class or "mine_document",
                    submitted_date=mine_document.upload_date,
                )
            )
        return documents
