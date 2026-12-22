import json
import logging
import os
import tempfile
from contextlib import contextmanager
from typing import Dict, List

import redis as redis_lib
from app.celery import CACHE_REDIS_URL, celery_app
from app.common.types.context import context
from app.pipelines.document_search.artifact_registration_client import (
    upload_document_artifacts,
)
from app.pipelines.document_search.document_search_pipeline import (
    now_document_search_search_client,
)
from app.pipelines.document_search.config import config
from app.pipelines.document_search.indexing import (
    delete_document_chunks,
    delete_record_chunks,
    embed_chunks,
    extract_and_chunk_file,
    push_to_index,
)
from app.pipelines.mine_search.record_templates import build_records, source_types
from app.pipelines.mine_search.record_indexing import (
    build_record_chunks,
    record_hash_key,
)
from app.pipelines.permit_condition_extraction.permit_condition_pipeline import (
    permit_condition_pipeline,
)

logger = logging.getLogger(__name__)
_record_hash_redis = redis_lib.Redis.from_url(CACHE_REDIS_URL, decode_responses=True)


def _phase_percent(phase_start: int, phase_end: int, done: int, total: int) -> int:
    if total == 0:
        return phase_end
    return phase_start + int((done / total) * (phase_end - phase_start))


def _update_task_progress(task, stage: str, percent: int, **meta) -> None:
    payload = {
        "stage": stage,
        "percent": percent,
    }
    payload.update(meta)
    task.update_state(state="PROGRESS", meta=payload)


def _accumulate_upload_totals(target: Dict[str, int], source: Dict[str, int]) -> None:
    for key in target:
        target[key] += int(source.get(key, 0) or 0)


def _enrich_artifact_chunks_with_uploaded_documents(chunks: List[dict], artifact_documents: List[dict]) -> None:
    artifact_documents_by_id: Dict[str, dict] = {
        (artifact_doc.get('artifact_id') or ''): artifact_doc
        for artifact_doc in (artifact_documents or [])
        if artifact_doc.get('artifact_id')
    }
    if not artifact_documents_by_id:
        return

    for chunk in chunks:
        artifact_id = chunk.get('artifact_id')
        if not artifact_id:
            continue

        artifact_doc = artifact_documents_by_id.get(artifact_id)
        if not artifact_doc:
            continue

        chunk['artifact_document_manager_guid'] = artifact_doc.get('document_manager_guid')
        chunk['artifact_object_store_path'] = artifact_doc.get('object_store_path')


def _register_artifacts_for_document(
    *,
    now_application_guid: str | None,
    doc_meta: dict,
    artifacts: List[dict],
    all_chunks: List[dict],
    artifact_upload_totals: Dict[str, int],
) -> None:
    if not artifacts or not (now_application_guid or doc_meta.get('mine_guid')):
        return

    registration_result = upload_document_artifacts(
        source_document_manager_guid=doc_meta.get('document_manager_guid'),
        mine_guid=doc_meta.get('mine_guid'),
        now_application_guid=now_application_guid,
        now_application_document_xref_guid=doc_meta.get('now_application_document_xref_guid'),
        artifacts=artifacts,
        include_upload_stats=True,
    )
    if not isinstance(registration_result, dict):
        return

    upload_stats = registration_result.get('upload_stats') or {}
    _accumulate_upload_totals(artifact_upload_totals, upload_stats)

    _enrich_artifact_chunks_with_uploaded_documents(
        all_chunks,
        registration_result.get('artifact_documents') or [],
    )


def _collect_document_chunks(
    *,
    task,
    scope_type: str,
    scope_guid: str,
    now_application_guid: str | None,
    tmp_paths: list,
    doc_metadata_list: list,
    usage_records: list,
) -> tuple[List[dict], Dict[str, int]]:
    total_files = len(tmp_paths)
    all_chunks: List[dict] = []
    artifact_upload_totals: Dict[str, int] = {
        'candidates': 0,
        'uploaded': 0,
        'skipped': 0,
        'failed': 0,
    }

    for idx, (tmp_path, doc_meta) in enumerate(zip(tmp_paths, doc_metadata_list)):
        doc_guid = doc_meta.get("document_manager_guid", "")

        _update_task_progress(
            task,
            "deleting",
            _phase_percent(0, 15, idx, total_files),
            files_processed=idx,
            total_files=total_files,
        )
        if doc_guid and now_document_search_search_client:
            scope_field = "mine_guid" if scope_type == "mine" else "now_application_guid"
            delete_document_chunks(
                now_document_search_search_client,
                doc_guid,
                scope_field=scope_field,
                scope_guid=scope_guid,
            )

        _update_task_progress(
            task,
            "extracting",
            _phase_percent(15, 30, idx, total_files),
            files_processed=idx,
            total_files=total_files,
        )
        doc_now_guid = now_application_guid or doc_meta.get("now_application_guid")
        chunks, artifacts, document_usage = extract_and_chunk_file(
            tmp_path,
            doc_now_guid,
            doc_meta,
            return_usage=True,
        )
        source_type = doc_meta.get("source_type", "now_application")
        item_guid = doc_meta.get("record_id") or doc_meta.get("document_manager_guid")
        if not item_guid:
            raise ValueError("Document indexing usage requires a record or document identifier")
        usage_records.append({
            "source_type": source_type,
            "item_key": f"{source_type}:{item_guid}",
            "meter": "di_pages",
            "model": "prebuilt-layout",
            "quantity": document_usage["di_pages"],
        })
        _update_task_progress(
            task,
            "extracting",
            _phase_percent(15, 30, idx + 1, total_files),
            files_processed=idx + 1,
            total_files=total_files,
            usage=usage_records,
        )
        all_chunks.extend(chunks)

        _register_artifacts_for_document(
            now_application_guid=doc_now_guid,
            doc_meta=doc_meta,
            artifacts=artifacts,
            all_chunks=all_chunks,
            artifact_upload_totals=artifact_upload_totals,
        )

    return all_chunks, artifact_upload_totals


def _embed_chunk_batch(*, task, all_chunks: List[dict], usage_records: list) -> List[dict]:
    def on_embed_progress(done: int, total: int) -> None:
        _update_task_progress(
            task,
            "embedding",
            _phase_percent(30, 75, done, total),
            chunk_count=total,
            chunks_embedded=done,
            usage=usage_records,
        )

    def on_embed_usage(source_type: str, item_key: str, total_tokens: int) -> None:
        usage_records.append({
            "source_type": source_type,
            "item_key": item_key,
            "meter": "embedding_tokens",
            "model": config.openai.embedding_model,
            "quantity": total_tokens,
        })

    return embed_chunks(
        all_chunks,
        on_progress=on_embed_progress,
        on_usage=on_embed_usage,
    )


def _push_chunk_batch(*, task, chunks_with_embeddings: List[dict]) -> int:
    def on_push_progress(done: int, total: int) -> None:
        _update_task_progress(
            task,
            "pushing",
            _phase_percent(75, 100, done, total),
            chunk_count=total,
            chunks_pushed=done,
        )

    return push_to_index(now_document_search_search_client, chunks_with_embeddings, on_progress=on_push_progress)


def _run_document_indexing_task(
    *,
    task,
    scope_type: str,
    scope_guid: str,
    now_application_guid: str | None,
    tmp_paths: list,
    doc_metadata_list: list,
):
    try:
        total_files = len(tmp_paths)
        usage_records = []
        logger.info(
            "Indexing task started for %s %s (%d files)",
            scope_type,
            scope_guid,
            total_files,
        )

        all_chunks, artifact_upload_totals = _collect_document_chunks(
            task=task,
            scope_type=scope_type,
            scope_guid=scope_guid,
            now_application_guid=now_application_guid,
            tmp_paths=tmp_paths,
            doc_metadata_list=doc_metadata_list,
            usage_records=usage_records,
        )

        if not all_chunks:
            logger.warning("No indexable content found for %s %s", scope_type, scope_guid)
            return {"succeeded": 0, "chunk_count": 0, "usage": usage_records}

        total_chunks = len(all_chunks)
        logger.info("Embedding %d chunks for %s %s", total_chunks, scope_type, scope_guid)

        chunks_with_embeddings = _embed_chunk_batch(
            task=task,
            all_chunks=all_chunks,
            usage_records=usage_records,
        )

        logger.info("Pushing %d chunks to index for %s %s", total_chunks, scope_type, scope_guid)

        succeeded = _push_chunk_batch(task=task, chunks_with_embeddings=chunks_with_embeddings)

        logger.info(
            (
                "Indexed %d/%d chunks for %s %s "
                "(artifact uploads: candidates=%d uploaded=%d skipped=%d failed=%d)"
            ),
            succeeded,
            total_chunks,
            scope_type,
            scope_guid,
            artifact_upload_totals['candidates'],
            artifact_upload_totals['uploaded'],
            artifact_upload_totals['skipped'],
            artifact_upload_totals['failed'],
        )
        return {
            "succeeded": succeeded,
            "chunk_count": total_chunks,
            "artifact_uploads": artifact_upload_totals,
            "usage": usage_records,
        }

    finally:
        for path in tmp_paths:
            try:
                os.unlink(path)
            except OSError:
                pass


@celery_app.task(bind=True)
def run_document_indexing(
    self,
    scope_type: str,
    scope_guid: str,
    tmp_paths: list,
    doc_metadata_list: list,
):
    if scope_type not in {"mine", "now_application"}:
        raise ValueError(f"Unsupported document-indexing scope: {scope_type}")
    now_application_guid = scope_guid if scope_type == "now_application" else None
    return _run_document_indexing_task(
        task=self,
        scope_type=scope_type,
        scope_guid=scope_guid,
        now_application_guid=now_application_guid,
        tmp_paths=tmp_paths,
        doc_metadata_list=doc_metadata_list,
    )


def _index_record_items(self, mine_guid: str, items: list[dict]) -> dict:
    if now_document_search_search_client is None:
        raise RuntimeError("Search client is not available in this environment")

    all_chunks = []
    chunks_by_item = {}
    for item in items:
        if item.get("mine_guid") != mine_guid:
            raise ValueError("Record item mine_guid does not match the task scope.")
        key = (item["source_type"], str(item["record_id"]))
        chunks = [] if item.get("deleted") else build_record_chunks(item)
        chunks_by_item[key] = chunks
        all_chunks.extend(chunks)

    usage_records = []
    if all_chunks:
        def on_embed_progress(done: int, total: int) -> None:
            _update_task_progress(
                self,
                "embedding",
                _phase_percent(0, 80, done, total),
                chunk_count=total,
                chunks_embedded=done,
                usage=usage_records,
            )

        def on_embed_usage(source_type: str, item_key: str, total_tokens: int) -> None:
            usage_records.append(
                {
                    "source_type": source_type,
                    "item_key": item_key,
                    "meter": "embedding_tokens",
                    "model": config.openai.embedding_model,
                    "quantity": total_tokens,
                }
            )

        chunks_with_embeddings = embed_chunks(
            all_chunks,
            on_progress=on_embed_progress,
            on_usage=on_embed_usage,
        )
        succeeded = push_to_index(now_document_search_search_client, chunks_with_embeddings)
        if succeeded != len(chunks_with_embeddings):
            raise RuntimeError(
                f"Only {succeeded} of {len(chunks_with_embeddings)} record chunks were indexed."
            )

    for item in items:
        source_type = item["source_type"]
        record_id = str(item["record_id"])
        chunks = chunks_by_item[(source_type, record_id)]
        delete_record_chunks(
            now_document_search_search_client,
            mine_guid,
            source_type,
            record_id,
            keep_ids={chunk["id"] for chunk in chunks},
        )
        _record_hash_redis.set(
            record_hash_key(mine_guid, source_type, record_id),
            item["content_hash"],
        )

    return {
        "succeeded": len(items),
        "record_count": len(items),
        "chunk_count": len(all_chunks),
        "usage": usage_records,
    }


@celery_app.task(bind=True)
def run_mine_record_indexing(self, mine_guid: str, items: list[dict]):
    return _index_record_items(self, mine_guid, items)


def _odata_literal(value: str) -> str:
    return str(value).replace("'", "''")


def _indexed_record_hashes(mine_guid: str, keys: set[tuple[str, str]]) -> dict[tuple[str, str], str]:
    hashes = {}
    record_ids = sorted({record_id for _, record_id in keys})
    for start in range(0, len(record_ids), 50):
        batch = ",".join(_odata_literal(r) for r in record_ids[start:start + 50])
        results = now_document_search_search_client.search(
            search_text="*",
            filter=(
                f"mine_guid eq '{_odata_literal(mine_guid)}' "
                f"and search.in(record_id, '{batch}', ',')"
            ),
            select=["source_type", "record_id", "content_hash"],
            top=1000,
        )
        for result in results:
            key = (result["source_type"], result["record_id"])
            if key in keys:
                hashes[key] = result.get("content_hash")
    return hashes


def record_pending_key(index: str, doc_id: str) -> str:
    return f"mine_search_record_pending:{index}:{doc_id}"


def _record_owner_key(index: str, doc_id: str) -> str:
    return f"mine_search_record_owner:{index}:{doc_id}"


def _record_sync_lock_key(index: str, doc_id: str) -> str:
    return f"mine_search_record_sync_lock:{index}:{doc_id}"


def _delete_records(keys: set[tuple[str, str, str]]) -> int:
    removed = 0
    for mine_guid, source_type, record_id in keys:
        removed += delete_record_chunks(
            now_document_search_search_client, mine_guid, source_type, record_id
        )
        _record_hash_redis.delete(record_hash_key(mine_guid, source_type, record_id))
    return removed


@celery_app.task(bind=True, name="mine_search.sync_record_document", max_retries=120)
def sync_record_document(self, index: str, doc_id: str, deleted: bool = False):
    """Indexes the latest PGSync document of one record index, embedding only changed
    records and removing records the document no longer produces."""
    if now_document_search_search_client is None:
        raise RuntimeError("Search client is not available in this environment")
    lock_key = _record_sync_lock_key(index, doc_id)
    if not _record_hash_redis.set(lock_key, self.request.id, nx=True, ex=900):
        raise self.retry(countdown=5)
    try:
        owner_key = _record_owner_key(index, doc_id)
        previous = {
            tuple(entry.split("|", 2)) for entry in _record_hash_redis.smembers(owner_key)
        }
        items = []
        if not deleted:
            payload = _record_hash_redis.getdel(record_pending_key(index, doc_id))
            if payload is None:
                return {"status": "skipped"}
            source = json.loads(payload)
            items = build_records(index, source)
            if index == "mines" and source.get("deleted_ind"):
                # a soft-deleted mine drops every record scoped to it
                return {"status": "success", "removed_chunks": _delete_mine(source["mine_guid"])}

        current = {(i["mine_guid"], i["source_type"], i["record_id"]) for i in items}
        changed = []
        for mine_guid in {i["mine_guid"] for i in items}:
            mine_items = [i for i in items if i["mine_guid"] == mine_guid]
            indexed = _indexed_record_hashes(
                mine_guid, {(i["source_type"], i["record_id"]) for i in mine_items}
            )
            for item in mine_items:
                if indexed.get((item["source_type"], item["record_id"])) != item["content_hash"]:
                    changed.append(item)
        for mine_guid in {i["mine_guid"] for i in changed}:
            batch = [i for i in changed if i["mine_guid"] == mine_guid]
            for start in range(0, len(batch), 50):
                _index_record_items(self, mine_guid, batch[start:start + 50])

        removed = _delete_records(previous - current)
        _record_hash_redis.delete(owner_key)
        if current:
            _record_hash_redis.sadd(owner_key, *("|".join(k) for k in current))
        return {"status": "success", "indexed": len(changed), "removed_chunks": removed}
    finally:
        _record_hash_redis.delete(lock_key)


def _delete_mine(mine_guid: str) -> int:
    record_types = ",".join(source_types())
    results = now_document_search_search_client.search(
        search_text="*",
        filter=f"mine_guid eq '{_odata_literal(mine_guid)}' and search.in(source_type, '{record_types}', ',')",
        select=["source_type", "record_id"],
        top=1000,
    )
    keys = {
        (mine_guid, r["source_type"], r["record_id"])
        for r in results
        if r.get("record_id")
    }
    return _delete_records(keys)


@contextmanager
def task_context(task):
    t = context.set(task)

    try:
        yield
    finally:
        context.reset(t)


@celery_app.task(bind=True)
def run_permit_condition_pipeline(self, file_name: str, meta: dict):
    with task_context(self):
        pipeline = permit_condition_pipeline()

        self.update_state(
            state="PROGRESS", meta={"stage": "start", file_name: file_name, **meta}
        )

        result = pipeline.run(
            {
                "pdf_converter": {"file_path": file_name},
            }
        )["combine_metadata"]

        conditions = result["conditions"]

        return conditions.model_dump()
