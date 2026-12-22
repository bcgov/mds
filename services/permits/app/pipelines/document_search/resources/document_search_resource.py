import json
import logging
import os
import uuid
from pathlib import Path
from typing import AsyncIterator, List

import anyio
import redis as redis_lib

from app.common.utils.logging import sanitize_log
from app.celery import CACHE_REDIS_URL
from app.pipelines.document_search.document_search_pipeline import (
    now_document_search_retrieval_pipeline,
    now_document_search_search_client,
)
from app.pipelines.permit_condition_search.models.search_models import (
    IndexingResponse,
    IndexStats,
    SearchParams,
)
from app.pipelines.document_search.config import config
from azure.search.documents import SearchClient
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from haystack.dataclasses import ChatMessage
from openai import BadRequestError
from sse_starlette import ServerSentEvent
from sse_starlette.sse import EventSourceResponse

router = APIRouter()
logger = logging.getLogger(__name__)

FILE_UPLOAD_PATH = os.environ.get("FILE_UPLOAD_PATH", "/file-uploads")

# ---------------------------------------------------------------------------
# Redis key scheme:
#   now_doc_index:{now_guid}:{doc_guid}  — task_id for a single document
#   now_doc_index_tasks:{now_guid}       — Redis set of all task_ids for an application
#
# One Celery task is enqueued per document so files are processed one at a time
# and never accumulate in memory simultaneously. The set allows the status and
# cancel endpoints to aggregate across all tasks for an application.
# ---------------------------------------------------------------------------
_redis = redis_lib.Redis.from_url(CACHE_REDIS_URL, decode_responses=True)
_TASK_KEY_PREFIXES = {
    "now_application": "now_doc_index",
    "mine": "mine_doc_index",
}
_TASK_SET_PREFIXES = {
    "now_application": "now_doc_index_tasks",
    "mine": "mine_doc_index_tasks",
}
_TASK_KEY_TTL = 60 * 60 * 24 * 7  # 7 days

_RUNNING_STATES = {"PENDING", "STARTED", "PROGRESS", "RETRY"}


def _scope_prefix(prefixes: dict, scope_type: str) -> str:
    try:
        return prefixes[scope_type]
    except KeyError as exc:
        raise ValueError(f"Unsupported document-indexing scope: {scope_type}") from exc


def _task_key(scope_guid: str, document_manager_guid: str, scope_type: str = "now_application") -> str:
    return f"{_scope_prefix(_TASK_KEY_PREFIXES, scope_type)}:{scope_guid}:{document_manager_guid}"


def _task_key_pattern(scope_guid: str, scope_type: str = "now_application") -> str:
    return f"{_scope_prefix(_TASK_KEY_PREFIXES, scope_type)}:{scope_guid}:*"


def _task_set_key(scope_guid: str, scope_type: str = "now_application") -> str:
    return f"{_scope_prefix(_TASK_SET_PREFIXES, scope_type)}:{scope_guid}"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _validate_guid(value: str, label: str) -> None:
    try:
        uuid.UUID(value)
    except ValueError:
        raise HTTPException(400, f"{label} must be a valid UUID")


# ---------------------------------------------------------------------------
# Search endpoint
# ---------------------------------------------------------------------------

@router.post("/document_search/{now_application_guid}/search")
async def search_now_application_documents(
    now_application_guid: str, params: SearchParams
) -> EventSourceResponse:
    """
    Search documents within a specific NoW application and stream results via SSE.

    The now_application_guid from the URL path is injected as a mandatory AND filter
    before the query reaches Azure Search. Any additional filters in the request body
    are merged on top. This guarantees that results are scoped exclusively to the
    requested application — documents from other applications can never appear.
    """
    _validate_guid(now_application_guid, "now_application_guid")
    if now_document_search_retrieval_pipeline is None:
        raise HTTPException(503, "Search client is not available in this environment")
    return EventSourceResponse(
        _stream_search_results(now_application_guid, params),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "Content-Type": "text/event-stream",
            "X-Accel-Buffering": "no",
            "Transfer-Encoding": "chunked",
        },
    )


async def _stream_search_results(
    now_application_guid: str, params: SearchParams
) -> AsyncIterator[ServerSentEvent]:
    try:
        yield _format_event("status", {"message": "Starting search..."})

        # Always inject the now_application_guid filter — this is the isolation guarantee.
        guid_filter = {
            "operator": "AND",
            "conditions": [
                {
                    "field": "now_application_guid",
                    "operator": "==",
                    "value": now_application_guid,
                }
            ],
        }

        # Merge any caller-supplied filters under an AND with the guid filter.
        combined_filters = _merge_filters(guid_filter, params.filters)

        inputs = {
            "text_embedder": {"text": params.query},
            "retriever": {"query": params.query, "filters": combined_filters},
            "prompt_builder": {"question": params.query},
        }

        async for partial_output in now_document_search_retrieval_pipeline.run_async_generator(
            data=inputs,
            include_outputs_from={"retriever", "llm"},
        ):
            if "retriever" in partial_output:
                async for event in _process_documents(partial_output["retriever"]["documents"]):
                    yield event

            if "llm" in partial_output:
                async for event in _process_llm_output(partial_output["llm"]["replies"]):
                    yield event

    except BadRequestError as e:
        err = e.response.json() or {}
        message = err.get("error", {}).get("message", "Search failed. Please try again.")
        yield _format_event("error", {"message": message})

    except Exception as e:
        logger.exception("Error during NoW document search: %s", str(e))
        yield _format_event("error", {"message": "Search failed. Please try again."})


async def _process_documents(documents):
    doc_list = []
    facets = None

    if documents and "facets" in documents[0].meta:
        facets = documents[0].meta["facets"]
        for doc in documents:
            doc.meta.pop("facets")

    for doc in documents:
        doc_list.append({
            "id": doc.id,
            "content": doc.content,
            "meta": doc.meta,
            "score": doc.score,
        })

    yield _format_event("documents", {"documents": doc_list, "facets": facets})
    yield _format_event("ai_start", {})


async def _process_llm_output(replies: list[ChatMessage], include_usage: bool = False):
    for reply in replies:
        payload = {"answers": [reply.text]}
        if include_usage:
            payload["usage"] = _llm_usage(reply)
        yield _format_event("prompt", payload)
    yield _format_event("ai_complete", {})


def _format_event(event_type: str, data) -> ServerSentEvent:
    return ServerSentEvent(json.dumps(data), event=event_type)


def _task_usage(task_results) -> list:
    usage_records = []
    for result in task_results:
        payload = result.result if result.state == "SUCCESS" else result.info
        if isinstance(payload, dict):
            usage_records.extend(payload.get("usage") or [])
    return usage_records


def _llm_usage(reply: ChatMessage) -> list:
    metadata = getattr(reply, "meta", None)
    if not isinstance(metadata, dict):
        return []
    usage = metadata.get("usage")
    if not isinstance(usage, dict):
        return []

    model = metadata.get("model") or config.openai.deployment_name
    usage_records = []
    for meter, keys in (
        ("llm_input_tokens", ("prompt_tokens", "input_tokens")),
        ("llm_output_tokens", ("completion_tokens", "output_tokens")),
    ):
        quantity = next((usage[key] for key in keys if usage.get(key) is not None), None)
        if quantity is not None:
            usage_records.append({
                "meter": meter,
                "model": model,
                "quantity": quantity,
            })
    if not usage_records:
        logger.warning("LLM response metadata did not include input or output token counts")
    return usage_records


def _merge_filters(base: dict, extra: dict | None) -> dict:
    """
    Combines the mandatory guid filter with any additional caller-supplied filters.
    Both are wrapped under a top-level AND so neither can be bypassed.
    """
    if not extra:
        return base

    return {
        "operator": "AND",
        "conditions": [base, extra],
    }
