from uuid import UUID, uuid4

from sqlalchemy import or_
from werkzeug.exceptions import Conflict, NotFound

from app.api.mines.mine.models.mine import Mine
from app.api.mines.permits.permit.models.permit import Permit
from app.api.mines.search.collectors.registry import FILE_COLLECTORS
from app.api.mines.search.mine_search_service import MineSearchService
from app.api.mines.search.models import MineDocumentIndexItem, MineDocumentIndexRun
from app.config import Config
from app.extensions import db


class BulkLimitExceeded(ValueError):
    pass


class MineSearchBulkService:
    @staticmethod
    def _get_run(run_id: str) -> MineDocumentIndexRun:
        try:
            run_guid = UUID(str(run_id))
        except (TypeError, ValueError) as exc:
            raise ValueError("run_id must be a valid UUID.") from exc
        run = MineDocumentIndexRun.query.get(run_guid)
        if not run:
            raise NotFound("Index run not found.")
        return run

    @staticmethod
    def _mine_query(filters: dict | None = None, mine_guids: list[str] | None = None, q=None):
        filters = filters or {}
        unknown_filters = set(filters) - {"region", "major_mine_ind", "has_permits"}
        if unknown_filters:
            raise ValueError(f"Unknown mine filters: {sorted(unknown_filters)}")

        query = Mine.query.filter(Mine.deleted_ind.is_(False))
        if mine_guids is not None:
            if not isinstance(mine_guids, list) or not mine_guids:
                raise ValueError("mine_guids must be a non-empty array when provided.")
            try:
                normalized_guids = {UUID(str(guid)) for guid in mine_guids}
            except (TypeError, ValueError) as exc:
                raise ValueError("mine_guids must contain valid UUIDs.") from exc
            query = query.filter(Mine.mine_guid.in_(normalized_guids))

        region = filters.get("region")
        if region is not None:
            if not isinstance(region, str) or not region.strip():
                raise ValueError("region must be a non-empty string.")
            query = query.filter(Mine.mine_region == region.strip().upper())

        major_mine_ind = filters.get("major_mine_ind")
        if major_mine_ind is not None:
            if not isinstance(major_mine_ind, bool):
                raise ValueError("major_mine_ind must be a boolean.")
            query = query.filter(Mine.major_mine_ind.is_(major_mine_ind))

        has_permits = filters.get("has_permits")
        if has_permits is not None:
            if not isinstance(has_permits, bool):
                raise ValueError("has_permits must be a boolean.")
            permit_filter = Mine._permit_identities.any(
                Permit.permit_status_code != "D"
            )
            query = query.filter(permit_filter if has_permits else ~permit_filter)

        if q is not None:
            if not isinstance(q, str) or len(q) > 100:
                raise ValueError("q must be a string of at most 100 characters.")
            search_term = q.strip()
            if search_term:
                query = query.filter(
                    or_(
                        Mine.mine_name.ilike(f"%{search_term}%"),
                        Mine.mine_no.ilike(f"%{search_term}%"),
                    )
                )

        return query.order_by(Mine.mine_name.asc(), Mine.mine_guid.asc())

    @staticmethod
    def _source_types(source_types: list[str] | None) -> list[str]:
        if source_types is not None and (not isinstance(source_types, list) or not source_types):
            raise ValueError("source_types must be a non-empty array when provided.")
        selected = list(dict.fromkeys(source_types or FILE_COLLECTORS))
        unknown = set(selected) - set(FILE_COLLECTORS)
        if not selected or unknown:
            raise ValueError(f"Unknown or empty mine-search source types: {sorted(unknown)}")
        return selected

    @classmethod
    def _select_bulk_mines(
        cls,
        mine_guids: list[str] | None,
        filters: dict | None,
    ) -> list[Mine]:
        max_mines = Config.MINE_SEARCH_MAX_BULK_MINES
        if max_mines < 1:
            raise RuntimeError("MINE_SEARCH_MAX_BULK_MINES must be at least 1.")
        mines = cls._mine_query(filters, mine_guids).limit(max_mines + 1).all()
        if len(mines) > max_mines:
            raise BulkLimitExceeded(
                f"Bulk indexing is limited to {max_mines} mines per batch."
            )
        if not mines:
            raise ValueError("No mines match the bulk indexing selection.")
        return mines

    @staticmethod
    def _counts(mine_guid: str, source_types: list[str]) -> dict:
        document_count = sum(
            len(FILE_COLLECTORS[source_type].collect(mine_guid))
            for source_type in source_types
        )
        record_count = MineDocumentIndexItem.query.filter(
            MineDocumentIndexItem.mine_guid == mine_guid,
            MineDocumentIndexItem.item_key.like("%:record:%"),
        ).count()
        return {"doc_count": document_count, "record_count": record_count}

    @classmethod
    def dry_run(cls, mine_guids, filters, source_types, mode) -> dict:
        if mode not in {"changed", "full"}:
            raise ValueError("mode must be either 'changed' or 'full'.")
        selected_sources = cls._source_types(source_types)
        mines = cls._select_bulk_mines(mine_guids, filters)
        details = []
        for mine in mines:
            counts = cls._counts(str(mine.mine_guid), selected_sources)
            details.append({"mine_guid": str(mine.mine_guid), **counts})
        return {
            "mines": details,
            "totals": {
                "doc_count": sum(mine["doc_count"] for mine in details),
                "record_count": sum(mine["record_count"] for mine in details),
            },
            "cost_estimate": {
                "available": False,
                "reason": "Search cost rates have not been configured.",
            },
        }

    @classmethod
    def start_bulk(cls, mine_guids, filters, source_types, mode) -> dict:
        if mode not in {"changed", "full"}:
            raise ValueError("mode must be either 'changed' or 'full'.")
        if Config.MINE_SEARCH_MAX_CONCURRENT_BULK < 1:
            raise RuntimeError("MINE_SEARCH_MAX_CONCURRENT_BULK must be at least 1.")
        selected_sources = cls._source_types(source_types)
        mines = cls._select_bulk_mines(mine_guids, filters)
        batch_id = uuid4()
        run_ids = []
        skipped = []
        service = MineSearchService()

        for mine in mines:
            try:
                result = service.start_indexing(
                    str(mine.mine_guid),
                    source_types=selected_sources,
                    mode=mode,
                    trigger_type="bulk",
                    bulk_batch_id=batch_id,
                )
            except Conflict as exc:
                skipped.append(
                    {"mine_guid": str(mine.mine_guid), "reason": exc.description}
                )
                continue
            run_ids.append(result["run_id"])

        if not run_ids:
            raise Conflict("No runs were started; all selected mines already have active indexing runs.")

        return {
            "bulk_batch_id": str(batch_id),
            "run_ids": run_ids,
            "skipped": skipped,
        }

    @classmethod
    def get_mine_picker(
        cls,
        q: str | None,
        region: str | None,
        major_mine_ind: bool | None,
        has_permits: bool | None,
        page: int,
        per_page: int,
        mine_guid: str | None = None,
    ) -> dict:
        if page < 1 or per_page < 1 or per_page > 100:
            raise ValueError("page must be positive and per_page must be between 1 and 100.")
        filters = {
            "region": region,
            "major_mine_ind": major_mine_ind,
            "has_permits": has_permits,
        }
        query = cls._mine_query(filters, q=q)
        if mine_guid:
            try:
                selected_mine_guid = UUID(str(mine_guid))
            except (TypeError, ValueError) as exc:
                raise ValueError("mine_guid must be a valid UUID.") from exc
            query = query.filter(Mine.mine_guid == selected_mine_guid)
        total = query.count()
        mines = query.offset((page - 1) * per_page).limit(per_page).all()
        return {
            "mines": [
                {
                    "mine_guid": str(mine.mine_guid),
                    "mine_no": mine.mine_no,
                    "mine_name": mine.mine_name,
                    "region": mine.mine_region,
                    "major_mine_ind": mine.major_mine_ind,
                }
                for mine in mines
            ],
            "page": page,
            "per_page": per_page,
            "total": total,
        }

    @staticmethod
    def get_runs(
        bulk_batch_id,
        status,
        page: int,
        per_page: int,
        mine_guid: str | None = None,
    ) -> dict:
        if page < 1 or per_page < 1 or per_page > 100:
            raise ValueError("page must be positive and per_page must be between 1 and 100.")
        query = MineDocumentIndexRun.query
        if bulk_batch_id:
            try:
                batch_id = UUID(str(bulk_batch_id))
            except (TypeError, ValueError) as exc:
                raise ValueError("bulk_batch_id must be a valid UUID.") from exc
            query = query.filter_by(bulk_batch_id=batch_id)
        if status:
            if status not in {"running", "success", "partial", "error", "cancelled"}:
                raise ValueError("status is not a valid run state.")
            query = query.filter_by(status=status)
        if mine_guid:
            try:
                selected_mine_guid = UUID(str(mine_guid))
            except (TypeError, ValueError) as exc:
                raise ValueError("mine_guid must be a valid UUID.") from exc
            query = query.filter_by(mine_guid=selected_mine_guid)

        total = query.count()
        runs = (
            query.order_by(MineDocumentIndexRun.create_timestamp.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )
        return {
            "runs": [_serialize_run(run) for run in runs],
            "page": page,
            "per_page": per_page,
            "total": total,
        }

    @staticmethod
    def get_run(run_id: str) -> dict:
        run = MineSearchBulkService._get_run(run_id)
        return {
            **_serialize_run(run),
            "documents": run.document_results,
        }

    @staticmethod
    def cancel_run(run_id: str) -> dict:
        run = MineSearchBulkService._get_run(run_id)
        if run.status != "running":
            raise Conflict("Only a running index run can be cancelled.")
        latest = MineDocumentIndexRun.get_latest_by_mine_guid(run.mine_guid)
        if not latest or latest.mine_document_index_run_id != run.mine_document_index_run_id:
            raise Conflict("This run is no longer the active run for its mine.")
        return MineSearchService().cancel_indexing(str(run.mine_guid))

    @staticmethod
    def retry_run(run_id: str) -> dict:
        run = MineSearchBulkService._get_run(run_id)
        if run.status != "error" or not run.bulk_batch_id:
            raise Conflict("Only failed bulk runs can be retried.")
        latest = MineDocumentIndexRun.get_latest_by_mine_guid(run.mine_guid)
        if latest and latest.mine_document_index_run_id != run.mine_document_index_run_id:
            raise Conflict("Only the latest run for a mine can be retried.")

        return MineSearchService().start_indexing(
            str(run.mine_guid),
            source_types=run.source_types,
            mode=run.mode,
            trigger_type="bulk",
            bulk_batch_id=run.bulk_batch_id,
        )


def _serialize_run(run: MineDocumentIndexRun) -> dict:
    return {
        "run_id": str(run.mine_document_index_run_id),
        "mine_guid": str(run.mine_guid),
        "bulk_batch_id": str(run.bulk_batch_id) if run.bulk_batch_id else None,
        "status": run.status,
        "source_types": run.source_types,
        "mode": run.mode,
        "now_application_guid": str(run.now_application_guid) if run.now_application_guid else None,
        "trigger_type": run.trigger_type,
        "document_count": run.document_count,
        "record_count": run.record_count,
        "items_processed": run.items_processed,
        "error_count": run.error_count,
        "error_message": run.error_message,
        "last_run_start": run.last_run_start.isoformat() if run.last_run_start else None,
        "last_run_end": run.last_run_end.isoformat() if run.last_run_end else None,
    }
