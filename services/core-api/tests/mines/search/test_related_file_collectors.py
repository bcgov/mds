from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.api.incidents.models.mine_incident import MineIncident
from app.api.mines.documents.models.mine_document import MineDocument
from app.api.mines.explosives_permit.models.explosives_permit import ExplosivesPermit
from app.api.mines.incidents.models.mine_incident_document_xref import (
    MineIncidentDocumentXref,
)
from app.api.mines.reports.models.mine_report_submission import MineReportSubmission
from app.api.mines.search.collectors.related_collectors import (
    ExplosivesPermitCollector,
    IncidentCollector,
    NoticeOfDepartureCollector,
    ProjectCollector,
    ReportSubmissionCollector,
)
from app.api.notice_of_departure.models.notice_of_departure import NoticeOfDeparture


MINE_GUID = "3978b722-0416-4f3d-b8c1-f587f77a90e3"


def make_document(name="record.pdf", **overrides):
    values = {
        "document_name": name,
        "document_manager_guid": f"{name}-manager-guid",
        "mine_guid": MINE_GUID,
        "deleted_ind": False,
        "mine_document_bundle_id": None,
        "mine_document_guid": f"{name}-guid",
        "upload_date": date(2026, 1, 2),
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_report_submission_collector_uses_mine_submission_scope():
    document = make_document()
    foreign_document = make_document("foreign.pdf", mine_guid="another-mine")
    submission = SimpleNamespace(
        mine_report_submission_guid="submission-guid",
        submission_date=date(2026, 2, 3),
        documents=[document, foreign_document],
    )
    query = MagicMock()
    query.filter_by.return_value.all.return_value = [submission]

    with patch.object(MineReportSubmission, "query", query):
        manifest = ReportSubmissionCollector.collect(MINE_GUID)

    query.filter_by.assert_called_once_with(mine_guid=MINE_GUID)
    assert len(manifest) == 1
    assert manifest[0]["document_name"] == "record.pdf"
    assert manifest[0]["source_type"] == "report_submission"
    assert manifest[0]["source_guid"] == "submission-guid"
    assert manifest[0]["submitted_date"] == "2026-02-03"


def test_incident_collector_joins_documents_in_requested_mine():
    document = make_document()
    xref = SimpleNamespace(mine_document=document, mine_incident_id=47)
    query = MagicMock()
    query.join.return_value = query
    query.filter.return_value.all.return_value = [xref]

    with patch.object(MineIncidentDocumentXref, "query", query):
        manifest = IncidentCollector.collect(MINE_GUID)

    incident_join = next(args for args, _ in query.join.call_args_list if args[0] is MineIncident)
    assert incident_join[1].compare(
        MineIncidentDocumentXref.mine_incident_id == MineIncident.mine_incident_id
    )
    visibility_filters = " ".join(
        str(predicate) for predicate in query.filter.call_args.args
    )
    assert "mine_incident.deleted_ind" in visibility_filters
    assert "mine_incident.status_code" in visibility_filters
    assert manifest[0]["source_type"] == "incident"
    assert manifest[0]["source_guid"] == "47"


def test_explosives_collector_uses_only_permits_for_requested_mine():
    permit = SimpleNamespace(
        explosives_permit_guid="explosives-guid",
        mine_documents=[make_document()],
        explosives_permit_amendments=[
            SimpleNamespace(
                explosives_permit_amendment_guid="amendment-guid",
                deleted_ind=False,
                mine_documents=[make_document("amendment.pdf")],
            ),
            SimpleNamespace(deleted_ind=True, mine_documents=[make_document("deleted.pdf")]),
        ],
    )
    with patch.object(ExplosivesPermit, "find_by_mine_guid", return_value=[permit]) as find:
        manifest = ExplosivesPermitCollector.collect(MINE_GUID)

    find.assert_called_once_with(MINE_GUID)
    assert [item["source_guid"] for item in manifest] == [
        "explosives-guid",
        "amendment-guid",
    ]
    assert {item["source_type"] for item in manifest} == {"explosives_permit"}


def test_notice_of_departure_collector_excludes_deleted_departures():
    document = make_document()
    departure = SimpleNamespace(
        nod_guid="nod-guid",
        documents=[SimpleNamespace(mine_document=document)],
    )
    query = MagicMock()
    query.filter_by.return_value.all.return_value = [departure]

    with patch.object(NoticeOfDeparture, "query", query):
        manifest = NoticeOfDepartureCollector.collect(MINE_GUID)

    query.filter_by.assert_called_once_with(mine_guid=MINE_GUID, deleted_ind=False)
    assert manifest[0]["source_type"] == "notice_of_departure"
    assert manifest[0]["source_guid"] == "nod-guid"


def test_project_collector_includes_associated_documents_only():
    project_document = make_document(
        project_summary_document_xref=SimpleNamespace(project_summary_id=12)
    )
    generic_document = make_document("generic.pdf")
    with patch.object(
        MineDocument,
        "find_by_mine_guid",
        return_value=[project_document, generic_document],
    ):
        manifest = ProjectCollector.collect(MINE_GUID)

    assert [item["document_name"] for item in manifest] == ["record.pdf"]
    assert manifest[0]["source_type"] == "project"
    assert manifest[0]["source_guid"] == "12"
