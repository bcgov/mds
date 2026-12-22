import hashlib
import json
import logging
import tempfile
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timedelta

from app.api.mines.search.collectors.registry import get_file_collector
from app.api.mines.search.mine_search_service import MineSearchService
from app.api.mines.search.models import (
    MineDocumentIndexItem,
    MineDocumentIndexRun,
    MineDocumentIndexSource,
)
from app.api.services.document_manager_service import DocumentManagerService
from app.config import Config
from app.extensions import cache, db
from app.tasks.celery import celery
from celery import Task
from flask import current_app
from werkzeug.exceptions import BadGateway

logger = logging.getLogger(__name__)

MAX_DOCUMENT_DOWNLOADS = Config.MINE_SEARCH_MAX_CONCURRENT_DOCUMENTS
if MAX_DOCUMENT_DOWNLOADS < 1:
    raise ValueError("MINE_SEARCH_MAX_CONCURRENT_DOCUMENTS must be at least 1.")
POLL_INTERVAL_SECONDS = 10
STALE_RUN_AFTER = timedelta(minutes=90)
MAX_STATUS_POLLS = int(STALE_RUN_AFTER.total_seconds() / POLL_INTERVAL_SECONDS)
PENDING_HASH_TTL = int(STALE_RUN_AFTER.total_seconds()) + 3600


def _bulk_slot_key(slot: int) -> str:
    return f"mine_search:bulk_slot:{slot}"


def _bulk_run_slot_key(run_id: str) -> str:
    return f"mine_search:bulk_run_slot:{run_id}"


def _acquire_bulk_slot(run_id: str) -> int | None:
    for slot in range(Config.MINE_SEARCH_MAX_CONCURRENT_BULK):
        if cache.add(
            _bulk_slot_key(slot),
            run_id,
            timeout=int(STALE_RUN_AFTER.total_seconds()),
        ):
            if not cache.set(
                _bulk_run_slot_key(run_id),
                slot,
                timeout=int(STALE_RUN_AFTER.total_seconds()),
            ):
                cache.delete(_bulk_slot_key(slot))
                raise RuntimeError("Could not save the mine-search bulk slot.")
            return slot
    return None


def release_bulk_slot(run_id: str):
    slot = cache.get(_bulk_run_slot_key(run_id))
    if isinstance(slot, bytes):
        slot = slot.decode("utf-8")
    if slot is not None:
        holder_key = _bulk_slot_key(int(slot))
        holder = cache.get(holder_key)
        if isinstance(holder, bytes):
            holder = holder.decode("utf-8")
        if holder == run_id:
            cache.delete(holder_key)
    cache.delete(_bulk_run_slot_key(run_id))


class MineSearchIndexTaskBase(Task):
    def __call__(self, *args, **kwargs):
        from app.tasks.celery_entrypoint import celery_app

        with celery_app.app_context():
            return Task.__call__(self, *args, **kwargs)

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        from app.tasks.celery_entrypoint import celery_app

        with celery_app.app_context():
            run = MineDocumentIndexRun.query.get(args[0]) if args else None
            if run and run.status == "running":
                _mark_run_failed(
                    run,
                    _append_error_message(
                        run.error_message,
                        str(exc) or "Mine indexing task failed.",
                    ),
                    error_count=run.error_count + 1,
                )


@celery.task(
    bind=True,
    base=MineSearchIndexTaskBase,
    max_retries=MAX_STATUS_POLLS,
)
def run_mine_document_indexing(self, run_id: str):
    run = MineDocumentIndexRun.query.get(run_id)
    if not run or run.status != "running":
        return

    bulk_slot = None
    hold_bulk_slot = False
    if run.trigger_type == "bulk":
        if Config.MINE_SEARCH_MAX_CONCURRENT_BULK < 1:
            raise RuntimeError("MINE_SEARCH_MAX_CONCURRENT_BULK must be at least 1.")
        bulk_slot = _acquire_bulk_slot(run_id)
        if bulk_slot is None:
            raise self.retry(countdown=POLL_INTERVAL_SECONDS)
        run = MineDocumentIndexRun.query.get(run_id)
        if not run or run.status != "running":
            release_bulk_slot(run_id)
            return

    service = MineSearchService()
    try:
        manifest_by_key = {}
        for source_type in run.source_types:
            collector = get_file_collector(source_type)
            if collector is None:
                raise ValueError(f"No file collector registered for {source_type}")
            collect_args = {"now_application_guid": str(run.now_application_guid)} if run.now_application_guid else {}
            for item in collector.collect(str(run.mine_guid), **collect_args):
                item_key = _item_key(item)
                manifest_by_key[item_key] = item

        manifest = list(manifest_by_key.values())
        run.document_count = len(manifest)
        run.document_results = [
            {
                "item_key": _item_key(item),
                "document_manager_guid": item["document_manager_guid"],
                "document_name": item.get("document_name"),
                "source_type": item["source_type"],
                "status": "pending",
                "error_message": None,
                "task_id": None,
            }
            for item in manifest
        ]
        db.session.commit()

        existing_items = MineDocumentIndexItem.query.filter(
            MineDocumentIndexItem.mine_guid == run.mine_guid,
            MineDocumentIndexItem.source_type.in_(run.source_types),
        ).all()
        current_keys = set(manifest_by_key)
        # A run scoped to one application only sees part of the source, so it must not prune the rest.
        stale_keys = [] if run.now_application_guid else [
            item.item_key for item in existing_items if item.item_key not in current_keys
        ]
        for stale_batch in _batches(stale_keys, 500):
            service.prune_index(str(run.mine_guid), stale_batch)

        item_hashes = {item.item_key: item.content_hash for item in existing_items}
        flask_app = current_app._get_current_object()
        queued_count = 0
        downloaded_count = 0
        pending_hashes = {}
        queued_tasks = {}
        for batch in _batches(manifest, MAX_DOCUMENT_DOWNLOADS):
            run = MineDocumentIndexRun.query.get(run_id)
            if not run or run.status != "running":
                return

            _update_document_results(run, batch, "downloading")
            db.session.commit()
            prepared, failures = _download_batch(batch, flask_app)
            downloaded_count += len(prepared)
            if failures:
                for document, error in failures:
                    _update_document_results(run, [document], "error", str(error))
                run.error_count += len(failures)
                run.error_message = _append_error_message(
                    run.error_message,
                    _format_download_failures(failures),
                )
                db.session.commit()

            run = MineDocumentIndexRun.query.get(run_id)
            if not run or run.status != "running":
                for document in prepared:
                    document["file"].close()
                return

            changed_documents = []
            for document in prepared:
                if run.mode == "changed" and (
                    item_hashes.get(_item_key(document)) == document["content_hash"]
                ):
                    _update_document_results(run, [document], "skipped")
                    document["file"].close()
                    continue
                changed_documents.append(document)

            if not changed_documents:
                db.session.commit()
                continue

            pending_hashes.update(
                {
                    _item_key(document): document["content_hash"]
                    for document in changed_documents
                }
            )
            if not cache.set(
                _pending_hashes_key(run_id),
                json.dumps(pending_hashes),
                timeout=PENDING_HASH_TTL,
            ):
                raise RuntimeError("Could not save pending mine-search item hashes.")
            db.session.commit()

            # The same file can be listed under several sources; permits indexes it once.
            already_queued = [
                document for document in changed_documents
                if document["document_manager_guid"] in queued_tasks
            ]
            for document in already_queued:
                document["file"].close()
                _update_document_results(
                    run, [document], "running",
                    task_id=queued_tasks[document["document_manager_guid"]],
                )
            if already_queued:
                queued_count += len(already_queued)
                changed_documents = [
                    document for document in changed_documents
                    if document["document_manager_guid"] not in queued_tasks
                ]
                db.session.commit()
                if not changed_documents:
                    continue

            try:
                response = service.index_documents(
                    str(run.mine_guid), changed_documents, run_id=run_id
                )
            except Exception as exc:
                # A rejected batch must only fail its own documents, never the whole run.
                logger.exception("Could not queue mine-search documents for run %s", run_id)
                db.session.rollback()
                run = MineDocumentIndexRun.query.get(run_id)
                if run and run.status == "running":
                    _update_document_results(
                        run, changed_documents, "error", f"Could not start indexing: {exc}"
                    )
                    run.error_count += len(changed_documents)
                    run.error_message = _append_error_message(
                        run.error_message,
                        f"{len(changed_documents)} documents could not be queued: {exc}",
                    )
                    db.session.commit()
                continue
            finally:
                for document in changed_documents:
                    document["file"].close()

            run = MineDocumentIndexRun.query.get(run_id)
            if not run or run.status != "running":
                continue
            task_ids = {
                item["document_manager_guid"]: item["task_id"]
                for item in response.get("documents", [])
            }
            rejected = {
                item["document_manager_guid"]: item.get("error_message")
                for item in response.get("rejected", [])
            }
            queued_documents = []
            for document in changed_documents:
                guid = document["document_manager_guid"]
                if guid in task_ids:
                    queued_documents.append(document)
                    queued_tasks[guid] = task_ids[guid]
                    _update_document_results(
                        run, [document], "running", task_id=task_ids[guid]
                    )
                else:
                    _update_document_results(
                        run, [document], "error",
                        rejected.get(guid) or "Indexing was not started for this document.",
                    )
                    run.error_count += 1
            if len(queued_documents) != len(changed_documents):
                run.error_message = _append_error_message(
                    run.error_message,
                    f"{len(changed_documents) - len(queued_documents)} documents were not queued by the indexing service.",
                )
            db.session.commit()
            queued_count += len(queued_documents)

        if queued_count:
            poll_task = poll_mine_document_index_status.apply_async(
                args=[run_id],
                countdown=POLL_INTERVAL_SECONDS,
            )
            run = MineDocumentIndexRun.query.get(run_id)
            if run and run.status == "running":
                run.core_status_task_id = poll_task.id
                db.session.commit()
                hold_bulk_slot = bulk_slot is not None
            return

        run = MineDocumentIndexRun.query.get(run_id)
        if run and run.status == "running":
            if run.error_count and not _has_indexed_documents(run):
                _mark_run_failed(
                    run,
                    run.error_message or "No documents could be downloaded.",
                    error_count=run.error_count,
                )
            else:
                _mark_run_succeeded(
                    run,
                    downloaded_count,
                    error_count=run.error_count,
                    error_message=run.error_message,
                )
    except Exception:
        db.session.rollback()
        raise
    finally:
        if bulk_slot is not None and not hold_bulk_slot:
            release_bulk_slot(run_id)


@celery.task(
    bind=True,
    base=MineSearchIndexTaskBase,
    max_retries=MAX_STATUS_POLLS,
)
def poll_mine_document_index_status(self, run_id: str):
    run = MineDocumentIndexRun.query.get(run_id)
    if not run or run.status != "running":
        return

    if datetime.utcnow() - run.last_run_start > STALE_RUN_AFTER:
        _mark_run_failed(
            run,
            _append_error_message(
                run.error_message,
                "Indexing run timed out while waiting for permits status.",
            ),
            error_count=run.error_count + 1,
        )
        return

    try:
        status = MineSearchService().get_permits_index_status(str(run.mine_guid))
    except BadGateway as exc:
        logger.exception("Could not poll permits status for mine index run %s", run_id)
        raise self.retry(exc=exc, countdown=POLL_INTERVAL_SECONDS)
    state = status.get("status")
    _sync_document_results(run, status.get("documents", []))
    db.session.commit()
    if state == "running":
        raise self.retry(countdown=POLL_INTERVAL_SECONDS)

    if state == "success":
        run.items_processed = status.get(
            "items_processed",
            max(0, run.document_count - run.error_count),
        )
        error_count = run.error_count + status.get("error_count", 0)
        _mark_run_succeeded(
            run,
            run.items_processed,
            error_count=error_count,
            error_message=_append_error_message(
                run.error_message,
                status.get("error_message"),
            ),
        )
    elif state == "cancelled":
        _finish_document_results(run, "cancelled")
        run.status = "cancelled"
        run.last_run_end = datetime.utcnow()
        MineSearchService._discard_pending_item_hashes(run)
        db.session.commit()
        release_bulk_slot(run_id)
    elif _has_indexed_documents(run):
        _mark_run_succeeded(
            run,
            run.items_processed or 0,
            error_count=run.error_count + (status.get("error_count") or 1),
            error_message=_append_error_message(
                run.error_message,
                status.get("error_message"),
            ),
        )
    else:
        reported_error_count = status.get("error_count") or 1
        _mark_run_failed(
            run,
            _append_error_message(
                run.error_message,
                status.get("error_message")
                or f"Permits indexing ended with status {state!r}.",
            ),
            error_count=run.error_count + reported_error_count,
        )


def _download_and_hash(document: dict, flask_app):
    with flask_app.app_context():
        file_obj = tempfile.SpooledTemporaryFile(max_size=8 * 1024 * 1024, mode="w+b")
        try:
            filename, _ = DocumentManagerService.download_document_to_file(
                document["document_manager_guid"],
                file_obj,
                headers={},
            )
            digest = hashlib.sha256()
            file_obj.seek(0)
            while chunk := file_obj.read(1024 * 1024):
                digest.update(chunk)
            file_obj.seek(0)
            prepared = dict(document)
            prepared["file"] = file_obj
            prepared["file_name"] = filename
            prepared["content_hash"] = digest.hexdigest()
            return prepared
        except Exception:
            file_obj.close()
            raise


def _download_batch(
    documents: list[dict],
    flask_app,
) -> tuple[list[dict], list[tuple[dict, Exception]]]:
    with ThreadPoolExecutor(max_workers=MAX_DOCUMENT_DOWNLOADS) as executor:
        futures = [
            executor.submit(_download_and_hash, document, flask_app)
            for document in documents
        ]
        wait(futures)
        prepared = []
        failures = []
        for document, future in zip(documents, futures):
            try:
                prepared.append(future.result())
            except Exception as exc:
                logger.exception(
                    "Skipping mine-search document after download failed",
                    extra={
                        "mine_guid": document.get("mine_guid"),
                        "source_type": document.get("source_type"),
                        "document_manager_guid": document.get("document_manager_guid"),
                    },
                )
                failures.append((document, exc))
        return prepared, failures


def _format_download_failures(failures: list[tuple[dict, Exception]]) -> str:
    examples = []
    for document, error in failures[:5]:
        name = document.get("document_name") or document.get("document_manager_guid")
        examples.append(f"{name}: {error}")
    if len(failures) > len(examples):
        additional_count = len(failures) - len(examples)
        additional_noun = "failure" if additional_count == 1 else "failures"
        examples.append(f"{additional_count} additional {additional_noun} logged.")
    count = len(failures)
    noun = "document" if count == 1 else "documents"
    return f"{count} {noun} could not be downloaded: " + "; ".join(examples)


def _append_error_message(existing: str | None, addition: str | None) -> str:
    if not addition:
        return existing or ""
    if not existing:
        return addition
    return f"{existing}\n{addition}"


def _item_key(document: dict) -> str:
    return f"{document['source_type']}:{document['document_manager_guid']}"


def _update_document_results(
    run: MineDocumentIndexRun,
    documents: list[dict],
    status: str,
    error_message: str | None = None,
    task_id: str | None = None,
) -> None:
    keys = {_item_key(document) for document in documents}
    run.document_results = [
        {
            **item,
            "status": status,
            "error_message": error_message,
            "task_id": task_id or item.get("task_id"),
        } if item["item_key"] in keys else item
        for item in run.document_results or []
    ]
    run.items_processed = sum(
        item["status"] in {"success", "skipped", "no_content"}
        for item in run.document_results
    )


def _sync_document_results(run: MineDocumentIndexRun, documents: list[dict]) -> None:
    if run.document_results is None:
        return
    by_task = {item["task_id"]: item for item in documents if item.get("task_id")}
    run.document_results = [
        {
            **item,
            "status": by_task[item["task_id"]]["status"],
            "error_message": by_task[item["task_id"]].get("error_message"),
        }
        if item.get("task_id") in by_task and item["status"] == "running"
        else item
        for item in run.document_results or []
    ]
    run.items_processed = sum(
        item["status"] in {"success", "skipped", "no_content"}
        for item in run.document_results
    )


def _finish_document_results(
    run: MineDocumentIndexRun, status: str, error_message: str | None = None
) -> None:
    if run.document_results is None:
        return
    run.document_results = [
        {
            **item,
            "status": status if item["status"] == "running" else "not_processed",
            "error_message": error_message,
        }
        if item["status"] in {"pending", "downloading", "running"}
        else item
        for item in run.document_results or []
    ]


def _has_indexed_documents(run: MineDocumentIndexRun) -> bool:
    return any(
        item["status"] in {"success", "skipped", "no_content"}
        for item in run.document_results or []
    )


def _pending_hashes_key(run_id: str) -> str:
    return f"mine_search:pending_hashes:{run_id}"


def _batches(items: list, batch_size: int):
    for start in range(0, len(items), batch_size):
        yield items[start:start + batch_size]


def _mark_run_succeeded(
    run: MineDocumentIndexRun,
    items_processed: int,
    error_count: int = 0,
    error_message: str | None = None,
):
    now = datetime.utcnow()
    # Aggregate success alone cannot prove the outcome of an individual document.
    _finish_document_results(run, "unknown", "No document-level outcome was reported.")
    pending_key = _apply_pending_item_hashes(run, now)
    run.status = "partial" if error_count else "success"
    run.items_processed = (
        sum(item["status"] in {"success", "skipped", "no_content"} for item in run.document_results)
        if run.document_results is not None else items_processed
    )
    run.error_count = error_count
    run.error_message = error_message if error_count else None
    run.last_run_end = now

    for source_type in [] if run.now_application_guid else run.source_types:
        source = MineDocumentIndexSource.query.get((run.mine_guid, source_type))
        if source is None:
            source = MineDocumentIndexSource(
                mine_guid=run.mine_guid,
                source_type=source_type,
            )
            db.session.add(source)
        source.last_indexed = now
        source.indexed_count = MineDocumentIndexItem.query.filter_by(
            mine_guid=run.mine_guid,
            source_type=source_type,
        ).count()
        source.last_run_id = run.mine_document_index_run_id
    db.session.commit()
    release_bulk_slot(str(run.mine_document_index_run_id))
    logger.info(
        "Mine document index run completed",
        extra={
            "event": "mine_search.index_run.completed",
            "mine_guid": str(run.mine_guid),
            "run_id": str(run.mine_document_index_run_id),
            "items_processed": items_processed,
            "error_count": error_count,
            "status": run.status,
            "source_types": run.source_types,
        },
    )
    if pending_key:
        cache.delete(pending_key)


def _mark_run_failed(
    run: MineDocumentIndexRun,
    error_message: str,
    error_count: int = 1,
):
    _finish_document_results(
        run, "unknown", "Run stopped before this document's outcome was confirmed. See the run error for details."
    )
    run.status = "error"
    run.error_message = error_message
    run.error_count = error_count
    run.last_run_end = datetime.utcnow()
    MineSearchService._discard_pending_item_hashes(run)
    db.session.commit()
    release_bulk_slot(str(run.mine_document_index_run_id))
    logger.error(
        "Mine document index run failed",
        extra={
            "event": "mine_search.index_run.failed",
            "mine_guid": str(run.mine_guid),
            "run_id": str(run.mine_document_index_run_id),
            "error_count": error_count,
            "error_message": error_message,
        },
    )


def _apply_pending_item_hashes(run: MineDocumentIndexRun, indexed_at: datetime):
    cache_key = _pending_hashes_key(str(run.mine_document_index_run_id))
    pending_hashes = cache.get(cache_key)
    if not pending_hashes:
        return None
    if isinstance(pending_hashes, bytes):
        pending_hashes = pending_hashes.decode("utf-8")
    if isinstance(pending_hashes, str):
        pending_hashes = json.loads(pending_hashes)

    confirmed_keys = (
        {
            item["item_key"]
            for item in run.document_results
            if item["status"] in {"success", "no_content"}
        }
        if run.document_results is not None else None
    )
    for item_key, content_hash in pending_hashes.items():
        if confirmed_keys is not None and item_key not in confirmed_keys:
            continue
        source_type = item_key.partition(":")[0]
        item = MineDocumentIndexItem.query.get((run.mine_guid, source_type, item_key))
        if item is None:
            item = MineDocumentIndexItem(
                mine_guid=run.mine_guid,
                source_type=source_type,
                item_key=item_key,
                content_hash=content_hash,
                indexed_at=indexed_at,
            )
            db.session.add(item)
        else:
            item.content_hash = content_hash
            item.indexed_at = indexed_at
    return cache_key
