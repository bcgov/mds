from app.api.mines.mine.models.mine import Mine
from app.api.mines.search.collectors.base import is_indexable_document, to_manifest_item
from app.api.services.document_manager_service import DocumentManagerService
from app.config import Config
from datetime import timezone

from datetime import timezone
from dateutil.parser import isoparse
from flask import current_app


def _submitted_date(value):
    parsed = isoparse(value)
    # Azure Search DateTimeOffset fields reject timestamps without an offset.
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


class MmsArchiveCollector:
    """Archived MMS files live in the object store; Document Manager registers them as documents."""

    source_type = "mms_archive"

    @staticmethod
    def collect(mine_guid: str) -> list:
        mine = Mine.find_by_mine_guid(mine_guid)
        if mine is None or not mine.mine_no:
            return []

        documents = []
        for entry in DocumentManagerService.register_mms_archive(mine.mine_no):
            name = entry["path_display_name"]
            if entry["file_display_name"].startswith(".") or not is_indexable_document(
                name, entry["document_guid"]
            ):
                continue
            if entry["file_display_name"].startswith("."):
                continue
            modified = isoparse(entry["last_modified"])
            if modified.tzinfo is None:
                modified = modified.replace(tzinfo=timezone.utc)
            documents.append(
                to_manifest_item(
                    mine_guid=mine_guid,
                    source_type=MmsArchiveCollector.source_type,
                    source_guid=entry["document_guid"],
                    document_manager_guid=entry["document_guid"],
                    document_name=name,
                    document_type="mms_archive",
                    submitted_date=modified,
                )
            )

        limit = Config.MINE_SEARCH_MMS_ARCHIVE_MAX_FILES
        if len(documents) > limit:
            current_app.logger.warning(
                "Mine %s has %d archived MMS files; indexing the first %d.",
                mine.mine_no,
                len(documents),
                limit,
            )
            documents = sorted(documents, key=lambda d: d["document_name"])[:limit]
        return documents
