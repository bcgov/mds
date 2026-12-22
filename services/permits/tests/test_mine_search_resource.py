import asyncio
import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.pipelines.document_search.resources import mine_search_resource as resource
from app.pipelines.permit_condition_search.models.search_models import SearchParams
from haystack import Document

MINE_GUID = "3978b722-0416-4f3d-b8c1-f587f77a90e3"

def test_mine_search_uses_path_scope_and_drops_foreign_hits():
    foreign_guid = "74b59058-4be8-4efb-9a4f-2d991e4e63a2"
    mine_document = Document(
        id="mine-result",
        content="mine content",
        meta={
            "mine_guid": MINE_GUID,
            "source_type": "mine_document",
            "source_guid": "doc-guid",
            "source_label": "permit.pdf",
            "source_number": 1,
        },
        score=1.0,
    )
    foreign_document = Document(
        id="foreign-result",
        content="foreign content",
        meta={"mine_guid": foreign_guid, "source_type": "mine_document"},
        score=0.9,
    )

    class RetrievalPipeline:
        async def run_async_generator(self, data, include_outputs_from):
            self.data = data
            yield {"diversifier": {"documents": [mine_document, foreign_document]}}

    class AnswerPipeline:
        async def run_async_generator(self, data, include_outputs_from):
            self.data = data
            yield {
                "llm": {
                    "replies": [
                        SimpleNamespace(
                            text="## Summary\nA cited answer [1].",
                            meta={
                                "model": "gpt-4o",
                                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
                            },
                        )
                    ]
                }
            }

    retrieval_pipeline = RetrievalPipeline()
    answer_pipeline = AnswerPipeline()

    async def read_events():
        return [
            event
            async for event in resource._stream_mine_search_results(
                MINE_GUID,
                SearchParams(
                    query="permit",
                    filters={
                        "operator": "OR",
                        "conditions": [{"field": "mine_guid", "value": "another-mine"}],
                    },
                ),
            )
        ]

    with patch.object(
        resource, "mine_document_search_retrieval_pipeline", retrieval_pipeline
    ), patch.object(resource, "mine_document_search_answer_pipeline", answer_pipeline):
        events = asyncio.run(read_events())

    assert retrieval_pipeline.data["retriever"]["filters"]["conditions"] == [
        {
            "field": "mine_guid",
            "operator": "==",
            "value": MINE_GUID,
        }
    ]
    assert [
        document.meta["mine_guid"]
        for document in answer_pipeline.data["prompt_builder"]["documents"]
    ] == [MINE_GUID]
    assert [document["id"] for document in json.loads(events[0].data)["documents"]] == [
        "mine-result"
    ]
    answer_data = json.loads(
        next(event.data for event in events if event.event == "prompt")
    )
    assert answer_data["source_counts"] == {"mine_document": 1}
    assert answer_data["citations"][0]["mine_guid"] == MINE_GUID
    assert answer_data["usage"] == [
        {"meter": "llm_input_tokens", "model": "gpt-4o", "quantity": 10},
        {"meter": "llm_output_tokens", "model": "gpt-4o", "quantity": 5},
    ]


def test_prune_mine_index_scopes_deletion_to_mine_and_item():
    search_client = MagicMock()
    search_client.search.side_effect = [
        [{"id": "chunk-1"}],
        [],
    ]
    search_client.delete_documents.return_value = [MagicMock(succeeded=True)]

    with patch.object(
        resource, "now_document_search_search_client", search_client
    ), patch.object(resource, "_redis", MagicMock()):
        result = asyncio.run(
            resource.prune_mine_index(
                MINE_GUID,
                resource.PruneRequest(remove_keys=["mine_document:doc-1"]),
            )
        )

    assert result == {"status": "success", "removed": 1}
    assert search_client.search.call_args_list[0].kwargs["filter"] == (
        f"mine_guid eq '{MINE_GUID}' and source_type eq 'mine_document' and "
        "(record_id eq 'doc-1' or document_manager_guid eq 'doc-1')"
    )


def test_prune_record_item_key_filters_by_record_id(monkeypatch):
    search_client = MagicMock()
    search_client.search.side_effect = [
        [],
    ]

    with patch.object(
        resource, "now_document_search_search_client", search_client
    ), patch.object(resource, "_redis", MagicMock()):
        result = asyncio.run(
            resource.prune_mine_index(
                MINE_GUID,
                resource.PruneRequest(remove_keys=["permit:record:42"]),
            )
        )

    assert result == {"status": "success", "removed": 0}
    assert search_client.search.call_args_list[0].kwargs["filter"] == (
        f"mine_guid eq '{MINE_GUID}' and source_type eq 'permit' and record_id eq '42'"
    )


def test_mine_index_status_returns_per_item_usage():
    usage = {
        "source_type": "mine_document",
        "item_key": "mine_document:doc-1",
        "meter": "embedding_tokens",
        "model": "text-embedding-3-small",
        "quantity": 42,
    }
    task_result = SimpleNamespace(
        id="task-1",
        state="SUCCESS",
        result={"succeeded": 2, "usage": [usage]},
        info=None,
    )
    redis = MagicMock()
    redis.smembers.return_value = {"task-1"}
    redis.keys.return_value = ["mine_doc_index:mine:doc"]
    redis.get.return_value = "task-1"

    async def get_status():
        return await resource.get_mine_indexing_status(MINE_GUID)

    with patch.object(resource, "_redis", redis), patch.object(
        resource.run_document_indexing.app,
        "AsyncResult",
        return_value=task_result,
    ), patch.object(resource, "now_document_search_search_client", MagicMock()):
        status = asyncio.run(get_status())

    assert status["status"] == "success"
    assert status["usage"] == [usage]


def test_mine_documents_are_queued_individually():
    metadata = [
        {"document_manager_guid": "doc-1", "source_type": "mine_document"},
        {"document_manager_guid": "doc-2", "source_type": "mine_document"},
    ]
    with (
        patch.object(resource, "_redis", MagicMock()) as redis,
        patch.object(resource, "now_document_search_search_client", MagicMock()),
        patch.object(resource, "_write_uploads", return_value=["/tmp/one", "/tmp/two"]),
        patch.object(resource.run_document_indexing, "delay", side_effect=[
            SimpleNamespace(id="task-1"), SimpleNamespace(id="task-2"),
        ]) as enqueue,
    ):
        redis.get.return_value = None
        result = asyncio.run(resource.index_mine_documents(
            MINE_GUID, [MagicMock(), MagicMock()], json.dumps(metadata),
        ))

    assert enqueue.call_count == 2
    assert enqueue.call_args_list[0].args[2] == ["/tmp/one"]
    assert enqueue.call_args_list[1].args[2] == ["/tmp/two"]
    assert result["documents"] == [
        {"document_manager_guid": "doc-1", "task_id": "task-1"},
        {"document_manager_guid": "doc-2", "task_id": "task-2"},
    ]


def test_conflicting_mine_document_is_rejected_without_blocking_others():
    metadata = [
        {"document_manager_guid": "busy", "source_type": "mine_document"},
        {"document_manager_guid": "free", "source_type": "mine_document"},
        {"document_manager_guid": "free", "source_type": "report_submission"},
    ]
    with (
        patch.object(resource, "_redis", MagicMock()) as redis,
        patch.object(resource, "now_document_search_search_client", MagicMock()),
        patch.object(resource, "_is_mine_task_running", side_effect=lambda task_id: task_id == "old"),
        patch.object(resource, "_write_uploads", return_value=["/tmp/free"]) as write_uploads,
        patch.object(resource.run_document_indexing, "delay", return_value=SimpleNamespace(id="task-1")) as enqueue,
    ):
        redis.get.side_effect = lambda key: (
            "run-1" if key.startswith("mine_doc_index_run:") and key.endswith(":busy")
            else "old" if key.endswith(":busy") else None
        )
        result = asyncio.run(resource.index_mine_documents(
            MINE_GUID, [MagicMock(), MagicMock(), MagicMock()], json.dumps(metadata), "run-1",
        ))

    assert len(write_uploads.call_args.args[0]) == 1
    enqueue.assert_called_once()
    assert result["documents"] == [{"document_manager_guid": "free", "task_id": "task-1"}]
    assert [item["document_manager_guid"] for item in result["rejected"]] == ["busy"]


def test_running_document_from_another_run_is_not_a_conflict():
    metadata = [{"document_manager_guid": "busy", "source_type": "mine_document"}]
    with (
        patch.object(resource, "_redis", MagicMock()) as redis,
        patch.object(resource, "now_document_search_search_client", MagicMock()),
        patch.object(resource, "_is_mine_task_running", return_value=True),
        patch.object(resource, "_write_uploads", return_value=["/tmp/busy"]),
        patch.object(resource.run_document_indexing, "delay", return_value=SimpleNamespace(id="task-1")),
    ):
        redis.get.side_effect = lambda key: "other-run" if key.startswith("mine_doc_index_run:") else "old"
        result = asyncio.run(resource.index_mine_documents(
            MINE_GUID, [MagicMock()], json.dumps(metadata), "run-2",
        ))

    assert result["rejected"] == []
    assert len(result["documents"]) == 1


def test_mine_status_reports_individual_success_and_failure():
    redis = MagicMock()
    keys = {
        f"mine_doc_index:{MINE_GUID}:doc-1": "task-1",
        f"mine_doc_index:{MINE_GUID}:doc-2": "task-2",
    }
    redis.keys.return_value = list(keys)
    redis.smembers.return_value = set(keys.values())
    redis.get.side_effect = keys.get
    results = {
        "task-1": SimpleNamespace(id="task-1", state="SUCCESS", result={"succeeded": 2, "chunk_count": 2}),
        "task-2": SimpleNamespace(id="task-2", state="FAILURE", result=RuntimeError("Extraction failed"), info=None),
    }
    with (
        patch.object(resource, "_redis", redis),
        patch.object(resource, "now_document_search_search_client", MagicMock()),
        patch.object(resource.run_document_indexing.app, "AsyncResult", side_effect=results.get),
    ):
        status = asyncio.run(resource.get_mine_indexing_status(MINE_GUID))
    assert status["status"] == "error"
    assert status["documents"] == [
        {"document_manager_guid": "doc-1", "task_id": "task-1", "status": "success", "error_message": None},
        {"document_manager_guid": "doc-2", "task_id": "task-2", "status": "error", "error_message": "Extraction failed"},
    ]


@pytest.mark.parametrize(
    "outcome, expected_status",
    [
        ({"succeeded": 1, "chunk_count": 2}, "error"),
        ({"succeeded": 0, "chunk_count": 0}, "no_content"),
    ],
)
def test_mine_document_is_not_labelled_indexed_without_all_chunks(outcome, expected_status):
    redis = MagicMock()
    redis.keys.return_value = [f"mine_doc_index:{MINE_GUID}:doc-1"]
    redis.smembers.return_value = {"task-1"}
    redis.get.return_value = "task-1"
    result = SimpleNamespace(id="task-1", state="SUCCESS", result=outcome)
    with (
        patch.object(resource, "_redis", redis),
        patch.object(resource, "now_document_search_search_client", MagicMock()),
        patch.object(resource.run_document_indexing.app, "AsyncResult", return_value=result),
    ):
        status = asyncio.run(resource.get_mine_indexing_status(MINE_GUID))
    assert status["documents"][0]["status"] == expected_status
    assert status["documents"][0]["error_message"]
