import json
import requests
from datetime import datetime, timedelta

from app.api.mines.mine.models.mine import Mine
from app.api.now_applications.models.now_application_identity import NOWApplicationIdentity
from app.api.mines.search.collectors.registry import FILE_COLLECTORS
from app.api.mines.search.models import (
    MineDocumentIndexItem,
    MineDocumentIndexRun,
    MineDocumentIndexSource,
)
from app.api.search.search.now_application_search_service import (
    NowApplicationSearchService,
)
from app.config import Config
from app.extensions import cache, db
from flask import current_app
from sseclient import SSEClient
from werkzeug.exceptions import BadGateway, Conflict, NotFound

SOURCE_LABELS = {
    "now_application": "Notice of Work application documents",
    "permit_amendment": "Permit amendment documents",
    "permit_package": "Permit package documents",
    "report_submission": "Report submission documents",
    "incident": "Incident documents",
    "explosives_permit": "Explosives permit documents",
    "notice_of_departure": "Notice of departure documents",
    "project": "Project documents",
    "mine_document": "Mine documents",
    "mms_archive": "Archived MMS files",
}


class MineSearchService(NowApplicationSearchService):
    stale_after = timedelta(minutes=90)

    @property
    def search_base(self):
        return f"{Config.PERMITS_ENDPOINT}/mine_search"

    def search(self, mine_guid: str, search_params: dict):
        current_app.logger.info(
            "Mine-search request started",
            extra={
                "event": "mine_search.request_started",
                "mine_guid": mine_guid,
            },
        )
        try:
            response = self.session.post(
                f"{self.search_base}/{mine_guid}/search",
                json={"query": search_params["query"]},
                stream=True,
                timeout=(10, 300),
            )
        except requests.RequestException as exc:
            current_app.logger.exception("Request to permits mine-search service failed")
            raise BadGateway("Could not search mine records in the permits service") from exc

        if not response.ok:
            response.close()
            current_app.logger.error(
                "Permits service returned %d searching mine %s",
                response.status_code,
                mine_guid,
            )
            raise BadGateway("Could not search mine records in the permits service")

        return self._enrich_and_scope_search(response, mine_guid)

    def start_indexing(
        self,
        mine_guid: str,
        source_types: list[str] | None = None,
        mode: str = "changed",
        trigger_type: str = "manual",
        bulk_batch_id=None,
        now_application_guid: str | None = None,
    ) -> dict:
        if mode not in {"changed", "full"}:
            raise ValueError("mode must be either 'changed' or 'full'")
        if trigger_type not in {"manual", "bulk", "scheduled"}:
            raise ValueError("trigger_type must be manual, bulk, or scheduled")

        selected_sources = list(dict.fromkeys(source_types or FILE_COLLECTORS))
        unknown_sources = set(selected_sources) - set(FILE_COLLECTORS)
        if not selected_sources or unknown_sources:
            raise ValueError(f"Unknown or empty mine-search source types: {sorted(unknown_sources)}")

        if now_application_guid:
            if selected_sources != ["now_application"]:
                raise ValueError("Application-scoped indexing only supports the now_application source.")
            if not NOWApplicationIdentity.query.filter_by(
                now_application_guid=now_application_guid, mine_guid=mine_guid
            ).first():
                raise NotFound("Notice of Work application not found for this mine.")

        mine = (
            Mine.query.filter_by(mine_guid=mine_guid)
            .with_for_update(of=Mine)
            .first()
        )
        if not mine:
            raise NotFound("Mine not found.")

        latest_run = MineDocumentIndexRun.get_latest_by_mine_guid(mine_guid)
        if latest_run and latest_run.status == "running" and (
            datetime.utcnow() - latest_run.last_run_start > self.stale_after
        ):
            latest_run.status = "error"
            timeout_message = (
                "Indexing run timed out with no status update from the search service."
            )
            latest_run.error_message = (
                f"{latest_run.error_message}\n{timeout_message}"
                if latest_run.error_message
                else timeout_message
            )
            latest_run.error_count += 1
            latest_run.last_run_end = datetime.utcnow()
            self._discard_pending_item_hashes(latest_run, commit=False)
            if latest_run.core_status_task_id:
                from app.tasks.celery import celery

                celery.control.revoke(latest_run.core_status_task_id, terminate=False)
            db.session.commit()
            if latest_run.trigger_type == "bulk":
                from app.api.mines.search.tasks import release_bulk_slot

                release_bulk_slot(str(latest_run.mine_document_index_run_id))

        active_run = (
            MineDocumentIndexRun.query.filter_by(mine_guid=mine_guid, status="running")
            .with_for_update()
            .first()
        )
        if active_run:
            raise Conflict("Indexing is already running for this mine.")

        run = MineDocumentIndexRun(
            mine_guid=mine_guid,
            status="running",
            source_types=selected_sources,
            mode=mode,
            trigger_type=trigger_type,
            bulk_batch_id=bulk_batch_id,
            now_application_guid=now_application_guid,
        )
        db.session.add(run)
        db.session.commit()

        try:
            from app.api.mines.search.tasks import run_mine_document_indexing

            task_options = {"args": [str(run.mine_document_index_run_id)]}
            if trigger_type == "bulk":
                task_options["priority"] = Config.MINE_SEARCH_BULK_TASK_PRIORITY
            task = run_mine_document_indexing.apply_async(**task_options)
        except Exception as exc:
            run.status = "error"
            run.error_message = str(exc)
            run.last_run_end = datetime.utcnow()
            db.session.commit()
            raise

        run.core_status_task_id = task.id
        db.session.commit()
        return {
            "run_id": str(run.mine_document_index_run_id),
            "status": run.status,
        }

    def get_sources(self, mine_guid: str) -> list[dict]:
        latest_run = MineDocumentIndexRun.get_latest_for_scope(mine_guid)
        rollups = {
            source.source_type: source
            for source in MineDocumentIndexSource.query.filter_by(mine_guid=mine_guid).all()
        }
        sources = []
        for source_type, collector in FILE_COLLECTORS.items():
            rollup = rollups.get(source_type)
            if latest_run and source_type in latest_run.source_types:
                status = latest_run.status
            else:
                status = "success" if rollup and rollup.last_indexed else "never_run"
            sources.append(
                {
                    "source_type": source_type,
                    "label": SOURCE_LABELS.get(source_type, source_type.replace("_", " ").title()),
                    "kind": "document",
                    "count": len(collector.collect(mine_guid)),
                    "last_indexed": _to_utc_isoformat(rollup.last_indexed)
                    if rollup
                    else None,
                    "records_as_of": _to_utc_isoformat(rollup.records_as_of)
                    if rollup
                    else None,
                    "status": status,
                }
            )
        return sources

    def get_permits_index_status(self, mine_guid: str) -> dict:
        try:
            response = self.session.get(
                f"{self.search_base}/{mine_guid}/index/status",
                timeout=10,
            )
        except requests.RequestException as exc:
            current_app.logger.exception("Request to permits mine-search service failed")
            raise BadGateway("Could not retrieve mine index status") from exc

        if not response.ok:
            current_app.logger.error(
                "Permits service returned %d fetching mine index status for %s",
                response.status_code,
                mine_guid,
            )
            raise BadGateway("Could not retrieve mine index status")

        return response.json()

    def get_index_status(self, mine_guid: str, now_application_guid: str | None = None) -> dict:
        """Use the tracked run's document outcomes, not mine-wide permits chunk totals."""
        run = MineDocumentIndexRun.get_latest_for_scope(mine_guid, now_application_guid)
        if run and run.status == "running" and (
            datetime.utcnow() - run.last_run_start > self.stale_after
        ):
            run.status = "error"
            timeout_message = (
                "Indexing run timed out with no status update from the search service."
            )
            run.error_message = (
                f"{run.error_message}\n{timeout_message}"
                if run.error_message
                else timeout_message
            )
            run.error_count += 1
            run.last_run_end = datetime.utcnow()
            self._discard_pending_item_hashes(run)
            db.session.commit()
            if run.core_status_task_id:
                from app.tasks.celery import celery

                celery.control.revoke(run.core_status_task_id, terminate=False)

        if not run and now_application_guid:
            return {"status": "never_run", "items_processed": 0, "error_count": 0, "usage": []}

        if not run:
            return self.get_permits_index_status(mine_guid)

        return {
            "run_id": str(run.mine_document_index_run_id),
            "status": run.status,
            "items_processed": run.items_processed,
            "error_count": run.error_count,
            "error_message": run.error_message,
            "last_run_start": _to_utc_isoformat(run.last_run_start),
            "last_run_end": _to_utc_isoformat(run.last_run_end),
            "document_count": run.document_count,
            "record_count": run.record_count,
            "now_application_guid": str(run.now_application_guid)
            if run.now_application_guid
            else None,
        }

    def index_documents(
        self, mine_guid: str, documents: list[dict], run_id: str | None = None
    ) -> dict:
        files = []
        metadata = []
        for document in documents:
            file_obj = document["file"]
            file_obj.seek(0)
            filename = document.get("file_name") or document.get("document_name") or "document"
            files.append(
                ("files", (filename, file_obj, "application/octet-stream"))
            )
            metadata.append(
                {
                    key: value
                    for key, value in document.items()
                    if key not in {"file", "file_name"}
                }
            )

        form_data = {"metadata": json.dumps(metadata)}
        if run_id:
            form_data["run_id"] = run_id

        try:
            response = self.session.post(
                f"{self.search_base}/{mine_guid}/index",
                files=files,
                data=form_data,
                timeout=(10, 300),
            )
        except requests.RequestException as exc:
            current_app.logger.exception("Request to permits mine-search indexing failed")
            raise BadGateway("Could not index mine documents in the permits service") from exc

        if response.status_code == 409:
            raise Conflict("One or more mine documents are already being indexed.")
        if not response.ok:
            current_app.logger.error(
                "Permits service returned %d indexing documents for mine %s",
                response.status_code,
                mine_guid,
            )
            raise BadGateway("Could not index mine documents in the permits service")
        return response.json()

    def cancel_indexing(self, mine_guid: str) -> dict:
        run = MineDocumentIndexRun.get_latest_by_mine_guid(mine_guid)
        if not run or run.status != "running":
            raise NotFound("No active mine indexing run found.")

        from app.tasks.celery import celery

        if run.core_status_task_id:
            celery.control.revoke(run.core_status_task_id, terminate=False)
        run.status = "cancelled"
        run.last_run_end = datetime.utcnow()
        self._discard_pending_item_hashes(run)
        db.session.commit()

        try:
            response = self.session.delete(
                f"{self.search_base}/{mine_guid}/index",
                timeout=10,
            )
        except requests.RequestException as exc:
            current_app.logger.exception("Request to permits mine-search cancellation failed")
            raise BadGateway("Could not cancel mine indexing in the permits service") from exc

        if response.status_code == 404:
            if run.trigger_type == "bulk":
                from app.api.mines.search.tasks import release_bulk_slot

                release_bulk_slot(str(run.mine_document_index_run_id))
            return {"status": "cancelled"}
        if not response.ok:
            current_app.logger.error(
                "Permits service returned %d cancelling indexing for mine %s",
                response.status_code,
                mine_guid,
            )
            raise BadGateway("Could not cancel mine indexing in the permits service")

        if run.trigger_type == "bulk":
            from app.api.mines.search.tasks import release_bulk_slot

            release_bulk_slot(str(run.mine_document_index_run_id))
        return response.json()

    def prune_index(self, mine_guid: str, remove_keys: list[str]) -> dict:
        if not remove_keys:
            return {"status": "success", "removed": 0}
        try:
            response = self.session.post(
                f"{self.search_base}/{mine_guid}/index/prune",
                json={"remove_keys": remove_keys},
                timeout=(10, 300),
            )
        except requests.RequestException as exc:
            current_app.logger.exception("Request to permits mine-search prune failed")
            raise BadGateway("Could not prune mine-search documents") from exc

        if not response.ok:
            current_app.logger.error(
                "Permits service returned %d pruning documents for mine %s",
                response.status_code,
                mine_guid,
            )
            raise BadGateway("Could not prune mine-search documents")

        MineDocumentIndexItem.query.filter(
            MineDocumentIndexItem.mine_guid == mine_guid,
            MineDocumentIndexItem.item_key.in_(remove_keys),
        ).delete(synchronize_session=False)
        db.session.commit()
        return response.json()

    @staticmethod
    def _discard_pending_item_hashes(run: MineDocumentIndexRun, commit: bool = True):
        from app.api.mines.search.tasks import _finish_document_results

        _finish_document_results(
            run,
            "cancelled" if run.status == "cancelled" else "unknown",
            run.error_message,
        )
        pending_key = _pending_hashes_key(run.mine_document_index_run_id)
        pending_hashes = cache.get(pending_key) or {}
        if isinstance(pending_hashes, bytes):
            pending_hashes = pending_hashes.decode("utf-8")
        if isinstance(pending_hashes, str):
            pending_hashes = json.loads(pending_hashes)
        if pending_hashes:
            MineDocumentIndexItem.query.filter(
                MineDocumentIndexItem.mine_guid == run.mine_guid,
                MineDocumentIndexItem.item_key.in_(pending_hashes),
            ).delete(synchronize_session=False)
        if commit:
            db.session.commit()
        cache.delete(pending_key)

    def _enrich_and_scope_search(self, upstream_response, mine_guid: str):
        token_cache = {}
        scope_violation = False
        source_counts = {}
        try:
            for event in SSEClient(upstream_response).events():
                if event.event == "documents" and event.data:
                    event, found_foreign_hit = self._filter_mine_documents_event(
                        event, mine_guid
                    )
                    scope_violation = scope_violation or found_foreign_hit
                    if event.event == "error":
                        yield self._serialize_sse_event(event)
                        return
                    source_counts = self._source_counts(json.loads(event.data)["documents"])
                    event = self._enrich_documents_event(event, token_cache)
                elif event.event == "prompt" and event.data:
                    if scope_violation:
                        yield self._serialize_sse_event(
                            self._error_event(
                                "Search returned a result outside this mine. Please try again."
                            )
                        )
                        return
                    event, found_foreign_citation = self._filter_mine_citations_event(
                        event, mine_guid
                    )
                    if found_foreign_citation:
                        yield self._serialize_sse_event(
                            self._error_event(
                                "Search returned a citation outside this mine. Please try again."
                            )
                        )
                        return
                    payload = json.loads(event.data)
                    payload["source_counts"] = source_counts
                    event.data = json.dumps(payload)

                yield self._serialize_sse_event(event)
        finally:
            upstream_response.close()

    def _filter_mine_documents_event(self, event, mine_guid: str):
        try:
            payload = json.loads(event.data)
        except (json.JSONDecodeError, TypeError):
            current_app.logger.warning("Ignoring malformed mine-search documents event")
            return self._error_event("Search returned an invalid response."), True

        if not isinstance(payload, dict):
            current_app.logger.warning("Ignoring mine-search documents event with invalid payload")
            return self._error_event("Search returned an invalid response."), True

        documents = payload.get("documents")
        if not isinstance(documents, list):
            current_app.logger.warning("Ignoring mine-search documents event without a document list")
            return self._error_event("Search returned an invalid response."), True

        scoped_documents = []
        found_foreign_hit = False
        for document in documents:
            meta = document.get("meta") if isinstance(document, dict) else None
            if not isinstance(meta, dict) or meta.get("mine_guid") != mine_guid:
                found_foreign_hit = True
                current_app.logger.warning(
                    "Dropped mine-search result outside requested scope: requested=%s hit=%s",
                    mine_guid,
                    meta.get("mine_guid") if isinstance(meta, dict) else None,
                )
                continue
            scoped_documents.append(document)

        payload["documents"] = scoped_documents
        if found_foreign_hit:
            payload["facets"] = None
        event.data = json.dumps(payload)
        return event, found_foreign_hit

    def _filter_mine_citations_event(self, event, mine_guid: str):
        try:
            payload = json.loads(event.data)
        except (json.JSONDecodeError, TypeError):
            current_app.logger.warning("Ignoring malformed mine-search prompt event")
            return self._error_event("Search returned an invalid response."), True

        if not isinstance(payload, dict):
            current_app.logger.warning("Ignoring mine-search prompt event with invalid payload")
            return self._error_event("Search returned an invalid response."), True

        citations = payload.get("citations")
        if not isinstance(citations, list):
            current_app.logger.warning("Mine-search prompt event is missing citations")
            return self._error_event("Search returned an invalid response."), True

        found_foreign_citation = any(
            not isinstance(citation, dict)
            or citation.get("mine_guid") != mine_guid
            for citation in citations
        )
        payload["citations"] = [
            citation
            for citation in citations
            if isinstance(citation, dict) and citation.get("mine_guid") == mine_guid
        ]
        event.data = json.dumps(payload)
        return event, found_foreign_citation

    @staticmethod
    def _source_counts(documents):
        source_ids_by_type = {}
        for document in documents:
            meta = document.get("meta") or {}
            source_type = meta.get("source_type") or "unknown"
            source_id = (
                meta.get("source_guid")
                or meta.get("record_id")
                or meta.get("document_manager_guid")
                or document.get("id")
            )
            source_ids_by_type.setdefault(source_type, set()).add(source_id)
        return {
            source_type: len(source_ids)
            for source_type, source_ids in source_ids_by_type.items()
        }

    @staticmethod
    def _error_event(message: str):
        from types import SimpleNamespace

        return SimpleNamespace(
            event="error",
            data=json.dumps({"message": message}),
            id=None,
            retry=None,
        )


def _to_utc_isoformat(value):
    return f"{value.isoformat()}Z" if value else None


def _pending_hashes_key(run_id):
    return f"mine_search:pending_hashes:{run_id}"
