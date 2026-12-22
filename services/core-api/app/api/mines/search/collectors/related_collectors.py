from sqlalchemy import or_

from app.api.incidents.models.mine_incident import MineIncident
from app.api.mines.documents.models.mine_document import MineDocument
from app.api.mines.explosives_permit.models.explosives_permit import ExplosivesPermit
from app.api.mines.incidents.models.mine_incident_document_xref import (
    MineIncidentDocumentXref,
)
from app.api.mines.reports.models.mine_report_submission import MineReportSubmission
from app.api.mines.search.collectors.base import (
    is_indexable_document,
    project_xrefs,
    to_manifest_item,
)
from app.api.notice_of_departure.models.notice_of_departure import NoticeOfDeparture


def _manifest_for_document(
    document,
    mine_guid: str,
    source_type: str,
    source_guid,
    submitted_date=None,
):
    if str(document.mine_guid) != str(mine_guid) or not is_indexable_document(
        document.document_name,
        document.document_manager_guid,
        deleted_ind=document.deleted_ind,
        mine_document_bundle_id=document.mine_document_bundle_id,
    ):
        return None

    return to_manifest_item(
        mine_guid=mine_guid,
        source_type=source_type,
        source_guid=source_guid,
        document_manager_guid=document.document_manager_guid,
        document_name=document.document_name,
        document_type=source_type,
        submitted_date=submitted_date or document.upload_date,
    )


class ReportSubmissionCollector:
    source_type = "report_submission"

    @staticmethod
    def collect(mine_guid: str) -> list:
        manifest = []
        submissions = MineReportSubmission.query.filter_by(mine_guid=mine_guid).all()
        for submission in submissions:
            for document in submission.documents:
                item = _manifest_for_document(
                    document,
                    mine_guid,
                    ReportSubmissionCollector.source_type,
                    submission.mine_report_submission_guid,
                    submission.submission_date,
                )
                if item:
                    manifest.append(item)
        return manifest


class IncidentCollector:
    source_type = "incident"

    @staticmethod
    def collect(mine_guid: str) -> list:
        xrefs = (
            MineIncidentDocumentXref.query.join(
                MineIncident,
                MineIncidentDocumentXref.mine_incident_id == MineIncident.mine_incident_id,
            )
            .join(
                MineDocument,
                MineIncidentDocumentXref.mine_document_guid
                == MineDocument.mine_document_guid,
            )
            .filter(
                MineDocument.mine_guid == mine_guid,
                MineDocument.deleted_ind.is_(False),
                MineIncident.deleted_ind.is_(False),
                or_(MineIncident.status_code.is_(None), MineIncident.status_code != "DFT"),
            )
            .all()
        )
        manifest = []
        for xref in xrefs:
            document = xref.mine_document
            item = _manifest_for_document(
                document,
                mine_guid,
                IncidentCollector.source_type,
                xref.mine_incident_id,
            )
            if item:
                manifest.append(item)
        return manifest


class ExplosivesPermitCollector:
    source_type = "explosives_permit"

    @staticmethod
    def collect(mine_guid: str) -> list:
        manifest = []
        for permit in ExplosivesPermit.find_by_mine_guid(mine_guid):
            for document in permit.mine_documents:
                item = _manifest_for_document(
                    document,
                    mine_guid,
                    ExplosivesPermitCollector.source_type,
                    permit.explosives_permit_guid,
                )
                if item:
                    manifest.append(item)
            for amendment in permit.explosives_permit_amendments:
                if amendment.deleted_ind:
                    continue
                for document in amendment.mine_documents:
                    item = _manifest_for_document(
                        document,
                        mine_guid,
                        ExplosivesPermitCollector.source_type,
                        amendment.explosives_permit_amendment_guid,
                    )
                    if item:
                        manifest.append(item)
        return manifest


class NoticeOfDepartureCollector:
    source_type = "notice_of_departure"

    @staticmethod
    def collect(mine_guid: str) -> list:
        manifest = []
        departures = NoticeOfDeparture.query.filter_by(
            mine_guid=mine_guid,
            deleted_ind=False,
        ).all()
        for departure in departures:
            for xref in departure.documents:
                item = _manifest_for_document(
                    xref.mine_document,
                    mine_guid,
                    NoticeOfDepartureCollector.source_type,
                    departure.nod_guid,
                )
                if item:
                    manifest.append(item)
        return manifest


class ProjectCollector:
    source_type = "project"

    @staticmethod
    def collect(mine_guid: str) -> list:
        manifest = []
        for document in MineDocument.find_by_mine_guid(mine_guid):
            xref = next(iter(project_xrefs(document)), None)
            if not xref:
                continue
            item = _manifest_for_document(
                document,
                mine_guid,
                ProjectCollector.source_type,
                (
                    getattr(xref, "project_summary_id", None)
                    or getattr(xref, "project_decision_package_id", None)
                    or getattr(xref, "major_mine_application_id", None)
                    or getattr(xref, "information_requirements_table_id", None)
                    or document.mine_document_guid
                ),
            )
            if item:
                manifest.append(item)
        return manifest
