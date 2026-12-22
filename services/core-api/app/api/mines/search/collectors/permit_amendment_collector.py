from app.api.mines.permits.permit_amendment.models.permit_amendment_document import (
    PermitAmendmentDocument,
)
from app.api.mines.search.collectors.base import (
    is_indexable_document,
    to_manifest_item,
)


class PermitAmendmentCollector:
    source_type = "permit_amendment"

    @staticmethod
    def collect(mine_guid: str) -> list:
        documents = (
            PermitAmendmentDocument.query.filter_by(
                mine_guid=mine_guid,
                deleted_ind=False,
            )
            .all()
        )
        manifest = []
        for document in documents:
            if not is_indexable_document(
                document.document_name,
                document.document_manager_guid,
                deleted_ind=document.deleted_ind,
            ):
                continue

            manifest.append(
                to_manifest_item(
                    mine_guid=mine_guid,
                    source_type=PermitAmendmentCollector.source_type,
                    source_guid=document.permit_amendment_document_guid,
                    document_manager_guid=document.document_manager_guid,
                    document_name=document.document_name,
                    document_type=PermitAmendmentCollector.source_type,
                    submitted_date=document.preamble_date,
                )
            )
        return manifest
