from app.api.mines.search.collectors.mine_document_collector import (
    MineDocumentCollector,
)
from app.api.mines.search.collectors.mms_archive_collector import (
    MmsArchiveCollector,
)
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

FILE_COLLECTORS = {
    MineDocumentCollector.source_type: MineDocumentCollector,
    MmsArchiveCollector.source_type: MmsArchiveCollector,
    PermitAmendmentCollector.source_type: PermitAmendmentCollector,
    NowApplicationCollector.source_type: NowApplicationCollector,
    PermitPackageCollector.source_type: PermitPackageCollector,
    ReportSubmissionCollector.source_type: ReportSubmissionCollector,
    IncidentCollector.source_type: IncidentCollector,
    ExplosivesPermitCollector.source_type: ExplosivesPermitCollector,
    NoticeOfDepartureCollector.source_type: NoticeOfDepartureCollector,
    ProjectCollector.source_type: ProjectCollector,
}


def get_file_collector(source_type: str):
    return FILE_COLLECTORS.get(source_type)
