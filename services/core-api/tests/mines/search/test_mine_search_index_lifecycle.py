from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.api.mines.mine.models.mine import Mine
from app.api.mines.search.mine_search_service import MineSearchService
from app.api.mines.search.models import MineDocumentIndexRun
from werkzeug.exceptions import Conflict, NotFound

MINE_GUID = "3978b722-0416-4f3d-b8c1-f587f77a90e3"


@pytest.mark.parametrize("now_application_guid", [None, "f9d1ea47-cc18-4d76-a478-54f31cdab816"])
@pytest.mark.parametrize(
    "run_status,document_count,items_processed",
    [("running", 0, 0), ("running", 1, 0), ("running", 3, 1), ("success", 3, 3)],
)
def test_get_index_status_uses_run_not_mine_wide_permits_status(
    app, now_application_guid, run_status, document_count, items_processed
):
    run = SimpleNamespace(
        mine_document_index_run_id="run-guid",
        status=run_status,
        last_run_start=datetime.utcnow(),
        last_run_end=None if run_status == "running" else datetime.utcnow(),
        document_count=document_count,
        record_count=0,
        items_processed=items_processed,
        error_count=0,
        error_message=None,
        now_application_guid=now_application_guid,
    )
    service = MineSearchService()
    with (
        app.app_context(),
        patch.object(MineDocumentIndexRun, "get_latest_for_scope", return_value=run) as latest,
        patch.object(
            service,
            "get_permits_index_status",
            return_value={"status": "success", "items_processed": 213, "error_count": 7},
        ) as permits_status,
    ):
        status = service.get_index_status(MINE_GUID, now_application_guid)

    latest.assert_called_once_with(MINE_GUID, now_application_guid)
    assert status["run_id"] == "run-guid"
    assert status["status"] == run_status
    assert status["document_count"] == document_count
    assert status["items_processed"] == items_processed
    assert status["error_count"] == 0
    assert status["error_message"] is None
    assert status["now_application_guid"] == now_application_guid
    assert (status["last_run_end"] is None) == (run_status == "running")
    permits_status.assert_not_called()


def test_start_indexing_locks_only_the_mine_row(app):
    query = MagicMock()
    query.filter_by.return_value = query
    query.with_for_update.return_value = query
    query.first.return_value = None

    with app.app_context(), patch.object(Mine, "query", query):
        with pytest.raises(NotFound):
            MineSearchService().start_indexing(MINE_GUID)

    query.with_for_update.assert_called_once_with(of=Mine)


@pytest.mark.parametrize("previous_status", ["success", "partial", "error", "cancelled"])
@pytest.mark.parametrize("trigger_type", ["manual", "bulk"])
def test_start_indexing_can_restart_immediately(app, previous_status, trigger_type):
    mine_query = MagicMock()
    mine_query.filter_by.return_value.with_for_update.return_value.first.return_value = (
        SimpleNamespace(mine_guid=MINE_GUID)
    )
    run_query = MagicMock()
    run_query.filter_by.return_value.with_for_update.return_value.first.return_value = None
    previous_run = SimpleNamespace(
        status=previous_status,
        last_run_start=datetime.utcnow(),
    )

    with (
        app.app_context(),
        patch.object(Mine, "query", mine_query),
        patch.object(MineDocumentIndexRun, "query", run_query),
        patch.object(
            MineDocumentIndexRun, "get_latest_by_mine_guid", return_value=previous_run
        ),
        patch("app.api.mines.search.mine_search_service.db.session.add"),
        patch("app.api.mines.search.mine_search_service.db.session.commit"),
        patch(
            "app.api.mines.search.tasks.run_mine_document_indexing.apply_async",
            return_value=SimpleNamespace(id="new-task"),
        ) as enqueue,
    ):
        result = MineSearchService().start_indexing(
            MINE_GUID, source_types=["mine_document"], trigger_type=trigger_type
        )

    assert result["status"] == "running"
    enqueue.assert_called_once()


def test_start_indexing_still_rejects_an_active_run(app):
    mine_query = MagicMock()
    mine_query.filter_by.return_value.with_for_update.return_value.first.return_value = (
        SimpleNamespace(mine_guid=MINE_GUID)
    )
    active_run = SimpleNamespace(status="running", last_run_start=datetime.utcnow())
    run_query = MagicMock()
    run_query.filter_by.return_value.with_for_update.return_value.first.return_value = active_run

    with (
        app.app_context(),
        patch.object(Mine, "query", mine_query),
        patch.object(MineDocumentIndexRun, "query", run_query),
        patch.object(
            MineDocumentIndexRun, "get_latest_by_mine_guid", return_value=active_run
        ),
        patch("app.api.mines.search.tasks.run_mine_document_indexing.apply_async") as enqueue,
    ):
        with pytest.raises(Conflict, match="already running"):
            MineSearchService().start_indexing(MINE_GUID)

    enqueue.assert_not_called()


def test_cancel_indexing_marks_run_cancelled_and_revokes_status_task(app):
    run = SimpleNamespace(
        mine_document_index_run_id="run-guid",
        status="running",
        core_status_task_id="status-task-id",
        last_run_end=None,
        mine_guid=MINE_GUID,
        trigger_type="manual",
    )
    service = MineSearchService()
    service._session = MagicMock()
    service._session.delete.return_value = SimpleNamespace(
        ok=True,
        status_code=200,
        json=lambda: {"status": "cancelled"},
    )

    with (
        app.app_context(),
        patch.object(MineDocumentIndexRun, "get_latest_by_mine_guid", return_value=run),
        patch.object(MineSearchService, "_discard_pending_item_hashes") as discard,
        patch("app.tasks.celery.celery.control.revoke") as revoke,
        patch("app.api.mines.search.mine_search_service.db.session.commit"),
    ):
        result = service.cancel_indexing(MINE_GUID)

    assert result == {"status": "cancelled"}
    assert run.status == "cancelled"
    assert run.last_run_end is not None
    discard.assert_called_once_with(run)
    revoke.assert_called_once_with("status-task-id", terminate=False)
    service._session.delete.assert_called_once_with(
        f"{service.search_base}/{MINE_GUID}/index",
        timeout=10,
    )


def test_get_index_status_marks_and_revokes_stale_run(app):
    run = SimpleNamespace(
        mine_document_index_run_id="run-guid",
        now_application_guid=None,
        status="running",
        last_run_start=datetime.utcnow() - timedelta(hours=2),
        last_run_end=None,
        error_count=0,
        error_message=None,
        core_status_task_id="stale-status-task",
        document_count=4,
        record_count=0,
        items_processed=1,
    )
    service = MineSearchService()

    with (
        app.app_context(),
        patch.object(MineDocumentIndexRun, "get_latest_for_scope", return_value=run),
        patch.object(MineSearchService, "_discard_pending_item_hashes") as discard,
        patch.object(service, "get_permits_index_status", return_value={"status": "running"}),
        patch("app.tasks.celery.celery.control.revoke") as revoke,
        patch("app.api.mines.search.mine_search_service.db.session.commit"),
    ):
        status = service.get_index_status(MINE_GUID)

    assert status["status"] == "error"
    assert status["run_id"] == "run-guid"
    assert status["error_count"] == 1
    assert status["document_count"] == 4
    assert run.last_run_end is not None
    discard.assert_called_once_with(run)
    revoke.assert_called_once_with("stale-status-task", terminate=False)


def test_cancel_indexing_rejects_when_no_run_is_active(app):
    with (
        app.app_context(),
        patch.object(MineDocumentIndexRun, "get_latest_by_mine_guid", return_value=None),
    ):
        with pytest.raises(NotFound):
            MineSearchService().cancel_indexing(MINE_GUID)

