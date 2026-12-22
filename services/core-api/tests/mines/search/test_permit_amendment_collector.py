from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.api.mines.permits.permit_amendment.models.permit_amendment_document import (
    PermitAmendmentDocument,
)
from app.api.mines.search.collectors.permit_amendment_collector import (
    PermitAmendmentCollector,
)


MINE_GUID = "3978b722-0416-4f3d-b8c1-f587f77a90e3"


def make_document(
    *,
    name="amendment.pdf",
    document_manager_guid="document-manager-guid",
    deleted_ind=False,
):
    return SimpleNamespace(
        document_name=name,
        document_manager_guid=document_manager_guid,
        deleted_ind=deleted_ind,
        permit_amendment_document_guid="amendment-document-guid",
        preamble_date=date(2026, 1, 2),
    )


def test_collect_returns_only_active_indexable_amendment_documents():
    documents = [
        make_document(),
        make_document(name="deleted.pdf", deleted_ind=True),
        make_document(name="map.KML"),
        make_document(name="missing.pdf", document_manager_guid=None),
    ]
    query = MagicMock()
    query.filter_by.return_value = query
    query.all.return_value = documents

    with patch.object(PermitAmendmentDocument, "query", query):
        manifest = PermitAmendmentCollector.collect(MINE_GUID)

    query.filter_by.assert_called_once_with(mine_guid=MINE_GUID, deleted_ind=False)
    assert manifest == [
        {
            "document_manager_guid": "document-manager-guid",
            "document_name": "amendment.pdf",
            "document_type": "permit_amendment",
            "mine_guid": MINE_GUID,
            "source_type": "permit_amendment",
            "source_guid": "amendment-document-guid",
            "source_label": "amendment.pdf",
            "submitted_date": "2026-01-02",
        }
    ]
