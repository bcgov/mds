import json
import logging
import os
import uuid
from typing import AsyncIterator, List, Optional

import anyio
import redis as redis_lib
from app.celery import CACHE_REDIS_URL
from app.pipelines.document_search.document_search_pipeline import (
    mine_document_search_answer_pipeline,
    mine_document_search_retrieval_pipeline,
    now_document_search_search_client,
)
from app.pipelines.document_search.indexing import delete_document_chunks
from app.pipelines.document_search.indexing import delete_record_chunks
from app.pipelines.document_search.resources.document_search_resource import (
    _RUNNING_STATES,
    _format_event,
    _llm_usage,
    _task_key,
    _task_key_pattern,
    _task_set_key,
    _task_usage,
    _validate_guid,
)
from app.pipelines.mine_search.record_indexing import record_hash_key
from app.pipelines.permit_condition_search.models.search_models import (
    SearchParams,
)
from app.tasks.tasks import run_document_indexing
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

router = APIRouter()
logger = logging.getLogger(__name__)

FILE_UPLOAD_PATH = os.environ.get("FILE_UPLOAD_PATH", "/file-uploads")
_redis = redis_lib.Redis.from_url(CACHE_REDIS_URL, decode_responses=True)
_TASK_KEY_TTL = 60 * 60 * 24 * 7


class PruneRequest(BaseModel):
    remove_keys: List[str]


def _mine_filter(mine_guid: str) -> str:
    return f"mine_guid eq '{mine_guid}'"


def _item_filter(mine_guid: str, item_key: str) -> str:
    source_type, separator, item_guid = item_key.partition(":")
    if not separator or not source_type or not item_guid:
        raise HTTPException(400, f"Invalid index item key: {item_key}")
    source_type = source_type.replace("'", "''")
    is_record_key = item_guid.startswith("record:")
    if is_record_key:
        item_guid = item_guid.removeprefix("record:")
        if not item_guid:
            raise HTTPException(400, f"Invalid index item key: {item_key}")
    item_guid = item_guid.replace("'", "''")
    item_match = (
        f"record_id eq '{item_guid}'"
        if is_record_key
        else f"(record_id eq '{item_guid}' or document_manager_guid eq '{item_guid}')"
    )
    return (
        f"{_mine_filter(mine_guid)} and source_type eq '{source_type}' and {item_match}"
    )


async def _write_uploads(files: List[UploadFile]) -> List[str]:
    tmp_paths = []
    try:
        for file in files:
            tmp_path = os.path.join(FILE_UPLOAD_PATH, str(uuid.uuid4()))
            tmp_paths.append(tmp_path)
            async with await anyio.open_file(tmp_path, "wb") as target:
                while chunk := await file.read(1024 * 1024):
                    await target.write(chunk)
    except Exception as exc:
        for path in tmp_paths:
            try:
                os.unlink(path)
            except OSError:
                pass
        logger.exception("Failed to store mine-search upload")
        raise HTTPException(500, "Failed to store uploaded files") from exc
    return tmp_paths


@router.post("/mine_search/{mine_guid}/search")
async def search_mine(mine_guid: str, params: SearchParams) -> EventSourceResponse:
    _validate_guid(mine_guid, "mine_guid")
    if (
        mine_document_search_retrieval_pipeline is None
        or mine_document_search_answer_pipeline is None
    ):
        raise HTTPException(
            503, "Mine search pipeline is not available in this environment"
        )
    return EventSourceResponse(
        _stream_mine_search_results(mine_guid, params),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "Content-Type": "text/event-stream",
            "X-Accel-Buffering": "no",
            "Transfer-Encoding": "chunked",
        },
    )


async def _stream_mine_search_results(
    mine_guid: str, params: SearchParams
) -> AsyncIterator:
    try:
        mandatory_filter = {
            "operator": "AND",
            "conditions": [
                {
                    "field": "mine_guid",
                    "operator": "==",
                    "value": mine_guid,
                }
            ],
        }
        inputs = {
            "text_embedder": {"text": params.query},
            "retriever": {"query": params.query, "filters": mandatory_filter},
            "scope_filter": {"mine_guid": mine_guid},
        }
        async for (
            partial_output
        ) in mine_document_search_retrieval_pipeline.run_async_generator(
            data=inputs,
            include_outputs_from={"diversifier"},
        ):
            if "diversifier" not in partial_output:
                continue
            documents = partial_output["diversifier"]["documents"]
            documents = [
                document
                for document in documents
                if document.meta.get("mine_guid") == mine_guid
            ]
            source_counts = _source_counts(documents)
            citations = _citations(documents, mine_guid)
            yield _format_event(
                "documents",
                {
                    "documents": [
                        _document_payload(document) for document in documents
                    ],
                    "facets": {
                        "source_type": [
                            {"value": source_type, "count": count}
                            for source_type, count in source_counts.items()
                        ]
                    },
                },
            )
            yield _format_event("ai_start", {})
            if not documents:
                yield _format_event(
                    "prompt",
                    {
                        "answer_markdown": (
                            "## Summary\nNo matching indexed sources were found for this mine.\n\n"
                            "## Evidence\nNo source excerpts were retrieved.\n\n"
                            "## Limitations\nThe available index may not cover all mine records."
                        ),
                        "source_counts": {},
                        "citations": [],
                        "usage": [],
                    },
                )
                yield _format_event("ai_complete", {})
                return

            async for (
                answer_output
            ) in mine_document_search_answer_pipeline.run_async_generator(
                data={
                    "prompt_builder": {
                        "question": params.query,
                        "documents": documents,
                    }
                },
                include_outputs_from={"llm"},
            ):
                if "llm" not in answer_output:
                    continue
                for reply in answer_output["llm"]["replies"]:
                    yield _format_event(
                        "prompt",
                        {
                            "answer_markdown": reply.text,
                            "source_counts": source_counts,
                            "citations": citations,
                            "usage": _llm_usage(reply),
                        },
                    )
            yield _format_event("ai_complete", {})
    except Exception:
        logger.exception("Mine-search request failed for mine %s", mine_guid)
        yield _format_event("error", {"message": "Search failed. Please try again."})


def _document_payload(document) -> dict:
    metadata = dict(document.meta)
    return {
        "id": document.id,
        "content": document.content,
        "meta": metadata,
        "score": document.score,
    }


def _source_counts(documents) -> dict:
    sources_by_type = {}
    for document in documents:
        source_type = document.meta.get("source_type") or "unknown"
        source_id = (
            document.meta.get("source_guid")
            or document.meta.get("record_id")
            or document.meta.get("document_manager_guid")
            or document.id
        )
        sources_by_type.setdefault(source_type, set()).add(source_id)
    return {
        source_type: len(source_ids)
        for source_type, source_ids in sources_by_type.items()
    }


def _citations(documents, mine_guid: str) -> list:
    return [
        {
            "n": document.meta.get("source_number"),
            "mine_guid": mine_guid,
            "source_type": document.meta.get("source_type"),
            "source_guid": document.meta.get("source_guid"),
            "source_label": document.meta.get("source_label")
            or document.meta.get("document_name"),
            "record_id": document.meta.get("record_id"),
            "document_manager_guid": document.meta.get("document_manager_guid"),
            "artifact_page_number": document.meta.get("artifact_page_number"),
        }
        for document in documents
    ]


def _run_key(mine_guid: str, document_guid: str) -> str:
    return f"mine_doc_index_run:{mine_guid}:{document_guid}"


@router.post("/mine_search/{mine_guid}/index")
async def index_mine_documents(
    mine_guid: str,
    files: List[UploadFile] = File(...),
    metadata: str = Form(...),
    run_id: Optional[str] = Form(None),
) -> dict:
    _validate_guid(mine_guid, "mine_guid")
    if now_document_search_search_client is None:
        raise HTTPException(503, "Search client is not available in this environment")
    try:
        doc_metadata_list = json.loads(metadata)
    except json.JSONDecodeError as exc:
        raise HTTPException(400, "metadata must be a valid JSON array") from exc
    if not isinstance(doc_metadata_list, list) or not all(
        isinstance(item, dict) for item in doc_metadata_list
    ):
        raise HTTPException(400, "metadata must be a valid JSON array of objects")
    if not files or len(files) != len(doc_metadata_list):
        raise HTTPException(
            400,
            f"files count ({len(files)}) must match metadata count ({len(doc_metadata_list)})",
        )

    for item in doc_metadata_list:
        item["mine_guid"] = mine_guid
        item.setdefault("source_type", "mine_document")
        item.setdefault("source_label", item.get("document_name"))

    task_set_key = _task_set_key(mine_guid, "mine")
    rejected = []
    accepted_indexes = []
    seen_guids = set()
    for index, item in enumerate(doc_metadata_list):
        document_guid = item.get("document_manager_guid")
        if not document_guid:
            raise HTTPException(400, "Each document must include document_manager_guid")
        if document_guid in seen_guids:
            continue
        seen_guids.add(document_guid)
        existing_task_id = _redis.get(_task_key(mine_guid, document_guid, "mine"))
        # Only a task started by the same run counts as a conflict.
        same_run = bool(run_id) and _redis.get(_run_key(mine_guid, document_guid)) == run_id
        if existing_task_id and same_run and _is_mine_task_running(existing_task_id):
            rejected.append({
                "document_manager_guid": document_guid,
                "error_message": f"Indexing already in progress for document {document_guid}.",
            })
            continue
        accepted_indexes.append(index)

    # A conflict on one document must not block the other documents in the batch.
    accepted_files = [files[index] for index in accepted_indexes]
    accepted_metadata = [doc_metadata_list[index] for index in accepted_indexes]
    tmp_paths = await _write_uploads(accepted_files) if accepted_files else []
    documents = []
    queued_paths = set()
    try:
        for path, item in zip(tmp_paths, accepted_metadata):
            task = run_document_indexing.delay("mine", mine_guid, [path], [item])
            queued_paths.add(path)
            _redis.setex(
                _task_key(mine_guid, item["document_manager_guid"], "mine"),
                _TASK_KEY_TTL,
                task.id,
            )
            if run_id:
                _redis.setex(
                    _run_key(mine_guid, item["document_manager_guid"]), _TASK_KEY_TTL, run_id
                )
            _redis.sadd(task_set_key, task.id)
            documents.append({
                "document_manager_guid": item["document_manager_guid"],
                "task_id": task.id,
            })
    except Exception as exc:
        for path in set(tmp_paths) - queued_paths:
            try:
                os.unlink(path)
            except OSError:
                logger.exception("Could not remove unqueued mine-search upload")
        logger.exception("Could not enqueue mine-search documents for mine %s", mine_guid)
        raise HTTPException(503, "Could not enqueue mine-search documents.") from exc
    _redis.expire(task_set_key, _TASK_KEY_TTL)
    return {
        "id": mine_guid,
        "status": "running" if documents else "success",
        "documents": documents,
        "rejected": rejected,
    }


def _is_mine_task_running(task_id: str) -> bool:
    return run_document_indexing.app.AsyncResult(task_id).state in _RUNNING_STATES


@router.get("/mine_search/{mine_guid}/index/status")
async def get_mine_indexing_status(mine_guid: str):
    _validate_guid(mine_guid, "mine_guid")
    if now_document_search_search_client is None:
        raise HTTPException(503, "Search client is not available in this environment")

    task_set_key = _task_set_key(mine_guid, "mine")
    task_ids = _redis.smembers(task_set_key)
    doc_keys = _redis.keys(_task_key_pattern(mine_guid, "mine"))
    if task_ids:
        latest_task_ids = {task_id for key in doc_keys if (task_id := _redis.get(key))}
        stale_task_ids = task_ids - latest_task_ids
        if stale_task_ids:
            _redis.srem(task_set_key, *stale_task_ids)
            task_ids -= stale_task_ids

    if task_ids:
        task_results = [
            run_document_indexing.app.AsyncResult(task_id) for task_id in task_ids
        ]
        states = [result.state for result in task_results]
        results_by_id = {result.id: result for result in task_results}
        documents = []
        for key in doc_keys:
            task_id = _redis.get(key)
            result = results_by_id.get(task_id)
            if result is None or ":record:" in key:
                continue
            state = result.state
            error_message = None
            if state in _RUNNING_STATES:
                document_status = "running"
            elif state == "SUCCESS":
                outcome = result.result or {}
                if outcome.get("succeeded", 0) < outcome.get("chunk_count", 0):
                    document_status = "error"
                    error_message = "Not all document chunks were indexed."
                elif outcome.get("chunk_count") == 0:
                    document_status = "no_content"
                    error_message = "No indexable content was found in this document."
                else:
                    document_status = "success"
            elif state == "FAILURE":
                document_status = "error"
                error_message = str(result.result)
            else:
                document_status = "cancelled"
            documents.append({
                "document_manager_guid": key.rsplit(":", 1)[-1],
                "task_id": task_id,
                "status": document_status,
                "error_message": error_message,
            })
        usage = _task_usage(task_results)
        if any(state in _RUNNING_STATES for state in states):
            active = [
                result for result in task_results if result.state in _RUNNING_STATES
            ]
            percentages = [(result.info or {}).get("percent", 0) for result in active]
            return {
                "status": "running",
                "items_processed": sum(state == "SUCCESS" for state in states),
                "error_count": 0,
                "percent": (
                    int(sum(percentages) / len(percentages)) if percentages else 0
                ),
                "usage": usage,
                "documents": documents,
            }
        failed = [result for result in task_results if result.state == "FAILURE"]
        failed_documents = [item for item in documents if item["status"] == "error"]
        if failed or failed_documents:
            return {
                "status": "error",
                "items_processed": 0,
                "error_count": len(failed_documents) or len(failed),
                "error_message": (
                    failed_documents[0]["error_message"]
                    if failed_documents else str(failed[0].result)
                ),
                "usage": usage,
                "documents": documents,
            }
        if all(state == "SUCCESS" for state in states):
            return {
                "status": "success",
                "items_processed": sum(
                    (result.result or {}).get("succeeded", 0) for result in task_results
                ),
                "error_count": 0,
                "usage": usage,
                "documents": documents,
            }
        return {
            "status": "cancelled",
            "items_processed": 0,
            "error_count": 0,
            "usage": usage,
            "documents": documents,
        }

    try:
        results = now_document_search_search_client.search(
            search_text="*",
            filter=_mine_filter(mine_guid),
            select=["id"],
            include_total_count=True,
            top=0,
        )
        count = results.get_count() or 0
    except Exception as exc:
        logger.exception("Could not retrieve index status for mine %s", mine_guid)
        raise HTTPException(502, "Could not retrieve status from Azure Search") from exc
    return {
        "status": "success" if count else "never_run",
        "items_processed": count,
        "error_count": 0,
        "usage": [],
    }


@router.delete("/mine_search/{mine_guid}/index")
async def cancel_mine_indexing(mine_guid: str):
    _validate_guid(mine_guid, "mine_guid")
    task_set_key = _task_set_key(mine_guid, "mine")
    task_ids = _redis.smembers(task_set_key)
    if not task_ids:
        raise HTTPException(404, "No active indexing tasks found for this mine")

    doc_keys = _redis.keys(_task_key_pattern(mine_guid, "mine"))
    for key in doc_keys:
        task_id = _redis.get(key)
        if task_id in task_ids:
            record_prefix = f"mine_doc_index:mine:{mine_guid}:record:"
            if key.startswith(record_prefix):
                source_type, separator, record_id = key[len(record_prefix) :].partition(
                    ":"
                )
                if separator and now_document_search_search_client:
                    delete_record_chunks(
                        now_document_search_search_client,
                        mine_guid,
                        source_type,
                        record_id,
                    )
                if separator:
                    _redis.delete(record_hash_key(mine_guid, source_type, record_id))
            else:
                document_guid = key.rsplit(":", 1)[-1]
                if now_document_search_search_client:
                    delete_document_chunks(
                        now_document_search_search_client,
                        document_guid,
                        scope_field="mine_guid",
                        scope_guid=mine_guid,
                    )
            _redis.delete(key)

    for task_id in task_ids:
        run_document_indexing.app.control.revoke(task_id, terminate=True)
        run_document_indexing.app.backend.store_result(
            task_id, result=None, state="REVOKED"
        )
    _redis.delete(task_set_key)
    return {"status": "cancelled"}


@router.post("/mine_search/{mine_guid}/index/prune")
async def prune_mine_index(
    mine_guid: str,
    params: PruneRequest,
):
    _validate_guid(mine_guid, "mine_guid")
    if now_document_search_search_client is None:
        raise HTTPException(503, "Search client is not available in this environment")
    removed = 0
    for item_key in params.remove_keys:
        filter_expression = _item_filter(mine_guid, item_key)
        while True:
            results = now_document_search_search_client.search(
                search_text="*",
                filter=filter_expression,
                select=["id"],
                top=500,
            )
            ids = [{"id": result["id"]} for result in results]
            if not ids:
                break
            delete_results = now_document_search_search_client.delete_documents(
                documents=ids
            )
            removed += sum(1 for result in delete_results if result.succeeded)
        source_type, _, record_key = item_key.partition(":record:")
        if record_key:
            _redis.delete(record_hash_key(mine_guid, source_type, record_key))
    return {"status": "success", "removed": removed}
