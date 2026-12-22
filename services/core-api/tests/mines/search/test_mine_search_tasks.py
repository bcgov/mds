from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from werkzeug.exceptions import Conflict

from app.api.mines.search import tasks
from app.api.mines.search.models import (
    MineDocumentIndexItem,
    MineDocumentIndexRun,
    MineDocumentIndexSource,
)

MINE_GUID = "3978b722-0416-4f3d-b8c1-f587f77a90e3"


def _document(document_guid):
    return {
        "mine_guid": MINE_GUID,
        "source_type": "mine_document",
        "document_manager_guid": document_guid,
        "document_name": f"{document_guid}.pdf",
    }


def test_download_batch_keeps_successes_when_another_document_fails(app):
    failed_document = _document("missing")
    successful_document = _document("available")

    def download(document, _):
        if document["document_manager_guid"] == "missing":
            raise RuntimeError("404 Not Found")
        return {**document, "file": BytesIO(b"document"), "content_hash": "hash"}

    with patch(
        "app.api.mines.search.tasks._download_and_hash",
        side_effect=download,
    ):
        prepared, failures = tasks._download_batch(
            [failed_document, successful_document],
            app,
        )

    assert [document["document_manager_guid"] for document in prepared] == ["available"]
    assert len(failures) == 1
    assert failures[0][0] == failed_document
    assert str(failures[0][1]) == "404 Not Found"
    prepared[0]["file"].close()


@pytest.mark.parametrize("all_downloads_fail", [False, True])
def test_index_task_continues_after_download_failures(app, all_downloads_fail):
    run = SimpleNamespace(
        mine_document_index_run_id="run-id",
        now_application_guid=None,
        mine_guid=MINE_GUID,
        status="running",
        trigger_type="manual",
        source_types=["mine_document"],
        mode="full",
        document_count=0,
        error_count=0,
        error_message=None,
        core_status_task_id=None,
        document_results=None,
    )
    run_query = MagicMock()
    run_query.get.return_value = run
    item_query = MagicMock()
    item_query.filter.return_value.all.return_value = []
    successful_document = _document("available")
    failed_document = _document("missing")

    def download(document, _):
        if all_downloads_fail or document["document_manager_guid"] == "missing":
            raise RuntimeError("404 Not Found")
        return {
            **document,
            "file": BytesIO(b"document"),
            "file_name": "available.pdf",
            "content_hash": "hash",
        }

    collector = SimpleNamespace(
        collect=lambda _: [failed_document, successful_document]
    )
    permits_service = MagicMock()
    permits_service.index_documents.return_value = {
        "documents": [{"document_manager_guid": "available", "task_id": "document-task"}],
    }
    poll_task = SimpleNamespace(id="poll-task-id")

    with (
        app.app_context(),
        patch.object(MineDocumentIndexRun, "query", run_query),
        patch.object(MineDocumentIndexItem, "query", item_query),
        patch("app.api.mines.search.tasks.get_file_collector", return_value=collector),
        patch(
            "app.api.mines.search.tasks._download_and_hash",
            side_effect=download,
        ),
        patch(
            "app.api.mines.search.tasks.MineSearchService",
            return_value=permits_service,
        ),
        patch(
            "app.api.mines.search.tasks.poll_mine_document_index_status.apply_async",
            return_value=poll_task,
        ),
        patch("app.api.mines.search.tasks.cache.set", return_value=True),
        patch("app.api.mines.search.tasks.db.session.commit"),
        patch("app.api.mines.search.tasks.release_bulk_slot"),
        patch("app.api.mines.search.tasks.MAX_DOCUMENT_DOWNLOADS", 1),
        patch("app.api.mines.search.tasks._mark_run_failed") as mark_failed,
    ):
        tasks.run_mine_document_indexing.run("run-id")  # type: ignore[attr-defined]

    assert run.document_count == 2
    outcomes = {item["document_manager_guid"]: item for item in run.document_results}
    assert outcomes["missing"]["status"] == "error"
    assert outcomes["missing"]["error_message"] == "404 Not Found"
    assert "missing.pdf" in run.error_message
    if all_downloads_fail:
        assert run.error_count == 2
        assert "available.pdf" in run.error_message
        permits_service.index_documents.assert_not_called()
        mark_failed.assert_called_once_with(
            run, run.error_message, error_count=2
        )
        assert run.core_status_task_id is None
        return

    assert run.error_count == 1
    mark_failed.assert_not_called()
    permits_service.index_documents.assert_called_once()
    submitted_documents = permits_service.index_documents.call_args.args[1]
    assert [document["document_manager_guid"] for document in submitted_documents] == [
        "available"
    ]
    assert run.core_status_task_id == "poll-task-id"
    assert outcomes["available"]["status"] == "running"
    assert outcomes["available"]["task_id"] == "document-task"
    submitted_documents[0]["file"].close()


def test_index_task_continues_when_a_batch_is_rejected(app):
    run = SimpleNamespace(
        mine_document_index_run_id="run-id",
        now_application_guid=None,
        mine_guid=MINE_GUID,
        status="running",
        trigger_type="manual",
        source_types=["mine_document"],
        mode="full",
        document_count=0,
        error_count=0,
        error_message=None,
        core_status_task_id=None,
        document_results=None,
    )
    run_query = MagicMock()
    run_query.get.return_value = run
    item_query = MagicMock()
    item_query.filter.return_value.all.return_value = []
    collector = SimpleNamespace(collect=lambda _: [_document("one"), _document("two")])
    permits_service = MagicMock()
    permits_service.index_documents.side_effect = [
        Conflict("One or more mine documents are already being indexed."),
        {"documents": [{"document_manager_guid": "two", "task_id": "task-2"}]},
    ]

    def download(document, _):
        return {**document, "file": BytesIO(b"x"), "file_name": "f.pdf", "content_hash": "h"}

    with (
        app.app_context(),
        patch.object(MineDocumentIndexRun, "query", run_query),
        patch.object(MineDocumentIndexItem, "query", item_query),
        patch("app.api.mines.search.tasks.get_file_collector", return_value=collector),
        patch("app.api.mines.search.tasks._download_and_hash", side_effect=download),
        patch("app.api.mines.search.tasks.MineSearchService", return_value=permits_service),
        patch(
            "app.api.mines.search.tasks.poll_mine_document_index_status.apply_async",
            return_value=SimpleNamespace(id="poll"),
        ),
        patch("app.api.mines.search.tasks.cache.set", return_value=True),
        patch("app.api.mines.search.tasks.db.session.commit"),
        patch("app.api.mines.search.tasks.db.session.rollback"),
        patch("app.api.mines.search.tasks.release_bulk_slot"),
        patch("app.api.mines.search.tasks.MAX_DOCUMENT_DOWNLOADS", 1),
        patch("app.api.mines.search.tasks._mark_run_failed") as mark_failed,
    ):
        tasks.run_mine_document_indexing.run("run-id")  # type: ignore[attr-defined]

    mark_failed.assert_not_called()
    outcomes = {item["document_manager_guid"]: item for item in run.document_results}
    assert outcomes["one"]["status"] == "error"
    assert "already being indexed" in outcomes["one"]["error_message"]
    assert outcomes["two"]["status"] == "running"
    assert run.error_count == 1
    assert run.core_status_task_id == "poll"


def test_index_task_continues_shares_one_permits_task_for_duplicate_documents(app):
    run = SimpleNamespace(
        mine_document_index_run_id="run-id",
        now_application_guid=None,
        mine_guid=MINE_GUID,
        status="running",
        trigger_type="manual",
        source_types=["mine_document"],
        mode="full",
        document_count=0,
        error_count=0,
        error_message=None,
        core_status_task_id=None,
        document_results=None,
    )
    run_query = MagicMock()
    run_query.get.return_value = run
    item_query = MagicMock()
    item_query.filter.return_value.all.return_value = []
    collector = SimpleNamespace(collect=lambda _: [_document("one"), _document("two"), {**_document("one"), "source_type": "incident"}])
    permits_service = MagicMock()
    permits_service.index_documents.side_effect = [
        {"documents": [{"document_manager_guid": "one", "task_id": "task-1"}]},
        {"documents": [{"document_manager_guid": "two", "task_id": "task-2"}]},
    ]

    def download(document, _):
        return {**document, "file": BytesIO(b"x"), "file_name": "f.pdf", "content_hash": "h"}

    with (
        app.app_context(),
        patch.object(MineDocumentIndexRun, "query", run_query),
        patch.object(MineDocumentIndexItem, "query", item_query),
        patch("app.api.mines.search.tasks.get_file_collector", return_value=collector),
        patch("app.api.mines.search.tasks._download_and_hash", side_effect=download),
        patch("app.api.mines.search.tasks.MineSearchService", return_value=permits_service),
        patch(
            "app.api.mines.search.tasks.poll_mine_document_index_status.apply_async",
            return_value=SimpleNamespace(id="poll"),
        ),
        patch("app.api.mines.search.tasks.cache.set", return_value=True),
        patch("app.api.mines.search.tasks.db.session.commit"),
        patch("app.api.mines.search.tasks.db.session.rollback"),
        patch("app.api.mines.search.tasks.release_bulk_slot"),
        patch("app.api.mines.search.tasks.MAX_DOCUMENT_DOWNLOADS", 1),
        patch("app.api.mines.search.tasks._mark_run_failed") as mark_failed,
    ):
        tasks.run_mine_document_indexing.run("run-id")  # type: ignore[attr-defined]

    mark_failed.assert_not_called()
    assert permits_service.index_documents.call_count == 2
    assert [item["task_id"] for item in run.document_results] == ["task-1", "task-2", "task-1"]
    assert {item["status"] for item in run.document_results} == {"running"}
    assert run.error_count == 0


def test_successful_index_run_is_partial_when_some_documents_failed(app):
    source = SimpleNamespace()
    source_query = MagicMock()
    source_query.get.return_value = source
    item_query = MagicMock()
    item_query.filter_by.return_value.count.return_value = 1

    with app.app_context():
        run = MineDocumentIndexRun(
            mine_guid=MINE_GUID,
            source_types=["mine_document"],
            status="running",
            error_count=0,
            error_message=None,
        )
        with (
            patch("app.api.mines.search.tasks._apply_pending_item_hashes"),
            patch.object(MineDocumentIndexSource, "query", source_query),
            patch.object(MineDocumentIndexItem, "query", item_query),
            patch("app.api.mines.search.tasks.db.session.add"),
            patch("app.api.mines.search.tasks.db.session.commit"),
            patch("app.api.mines.search.tasks.release_bulk_slot"),
        ):
            tasks._mark_run_succeeded(
                run,
                items_processed=1,
                error_count=1,
                error_message="1 document could not be downloaded.",
            )

    assert run.status == "partial"
    assert run.error_count == 1
    assert run.error_message == "1 document could not be downloaded."


def test_document_outcomes_are_matched_to_this_runs_tasks_and_preserve_download_errors():
    run = SimpleNamespace(document_results=[
        {"item_key": "mine_document:missing", "status": "error", "error_message": "404"},
        {"item_key": "mine_document:good", "status": "running", "task_id": "good-task"},
        {"item_key": "mine_document:bad", "status": "running", "task_id": "bad-task"},
        {"item_key": "mine_document:pending", "status": "pending"},
    ])
    tasks._sync_document_results(run, [
        {"task_id": "previous-task", "status": "success"},
        {"task_id": "good-task", "status": "success"},
        {"task_id": "bad-task", "status": "error", "error_message": "Extraction failed"},
    ])
    tasks._finish_document_results(run, "unknown", "Run stopped")

    assert [item["status"] for item in run.document_results] == [
        "error", "success", "error", "not_processed",
    ]
    assert run.document_results[0]["error_message"] == "404"
    assert run.document_results[2]["error_message"] == "Extraction failed"


def test_unconfirmed_document_is_not_reported_as_success():
    run = SimpleNamespace(document_results=[
        {"item_key": "mine_document:doc", "status": "running", "task_id": "current-task"},
    ])
    tasks._sync_document_results(run, [{"task_id": "old-task", "status": "success"}])
    tasks._finish_document_results(run, "unknown", "No outcome reported")
    assert run.document_results[0]["status"] == "unknown"


def test_poll_persists_document_outcomes_while_other_documents_are_running(app):
    run = SimpleNamespace(
        mine_guid=MINE_GUID,
        status="running",
        last_run_start=tasks.datetime.utcnow(),
        document_results=[
            {"item_key": "mine_document:done", "status": "running", "task_id": "done-task"},
            {"item_key": "mine_document:busy", "status": "running", "task_id": "busy-task"},
        ],
    )
    query = MagicMock()
    query.get.return_value = run
    with (
        app.app_context(),
        patch.object(MineDocumentIndexRun, "query", query),
        patch.object(tasks.MineSearchService, "get_permits_index_status", return_value={
            "status": "running",
            "documents": [
                {"task_id": "done-task", "status": "success"},
                {"task_id": "busy-task", "status": "running"},
            ],
        }),
        patch.object(tasks.poll_mine_document_index_status, "retry", side_effect=RuntimeError("poll pending")),
        patch("app.api.mines.search.tasks.db.session.commit") as commit,
    ):
        with pytest.raises(RuntimeError, match="poll pending"):
            tasks.poll_mine_document_index_status.run("run-id")

    commit.assert_called_once()
    assert [item["status"] for item in run.document_results] == ["success", "running"]
    assert run.items_processed == 1


def test_only_confirmed_documents_receive_indexed_hashes(app):
    run = SimpleNamespace(
        mine_guid=MINE_GUID,
        mine_document_index_run_id="run-id",
        document_results=[
            {"item_key": "mine_document:good", "status": "success"},
            {"item_key": "mine_document:unconfirmed", "status": "unknown"},
        ],
    )
    query = MagicMock()
    query.get.return_value = None
    with (
        app.app_context(),
        patch.object(MineDocumentIndexItem, "query", query),
        patch("app.api.mines.search.tasks.cache.get", return_value={
            "mine_document:good": "good-hash",
            "mine_document:unconfirmed": "unconfirmed-hash",
        }),
        patch("app.api.mines.search.tasks.db.session.add") as add,
    ):
        tasks._apply_pending_item_hashes(run, tasks.datetime.utcnow())

    add.assert_called_once()
    assert add.call_args.args[0].item_key == "mine_document:good"
