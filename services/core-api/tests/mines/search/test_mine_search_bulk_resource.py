from unittest.mock import Mock, call, patch
from uuid import uuid4
from types import SimpleNamespace

import pytest
from werkzeug.exceptions import Conflict

from app.api.mines.search.bulk_service import (
    BulkLimitExceeded,
    MineSearchBulkService,
)
from app.api.mines.search.models import MineDocumentIndexRun
from app.config import Config


FEATURE_FLAG_PATCH = (
    "app.api.mines.search.resources.mine_search_bulk_resource.is_feature_enabled"
)


def test_bulk_endpoints_require_view_all_role(test_client, auth_headers):
    response = test_client.post(
        "/mines/search/index/bulk",
        json={"mine_guids": [str(uuid4())], "dry_run": True},
        headers=auth_headers["base_auth_header"],
    )

    assert response.status_code == 403


def test_bulk_dry_run_returns_counts_and_unavailable_cost_estimate(
    test_client, auth_headers
):
    expected = {
        "mines": [{"mine_guid": str(uuid4()), "doc_count": 3, "record_count": 2}],
        "totals": {"doc_count": 3, "record_count": 2},
        "cost_estimate": {
            "available": False,
            "reason": "Search cost rates have not been configured.",
        },
    }
    with patch(FEATURE_FLAG_PATCH, return_value=True), patch.object(
        MineSearchBulkService,
        "dry_run",
        return_value=expected,
    ) as dry_run:
        response = test_client.post(
            "/mines/search/index/bulk",
            json={
                "mine_guids": [expected["mines"][0]["mine_guid"]],
                "source_types": ["mine_document"],
                "mode": "changed",
                "dry_run": True,
            },
            headers=auth_headers["full_auth_header"],
        )

    assert response.status_code == 200
    assert response.json == expected
    dry_run.assert_called_once_with(
        [expected["mines"][0]["mine_guid"]],
        None,
        ["mine_document"],
        "changed",
    )


def test_bulk_limit_returns_unprocessable_entity(test_client, auth_headers):
    with patch(FEATURE_FLAG_PATCH, return_value=True), patch.object(
        MineSearchBulkService,
        "start_bulk",
        side_effect=BulkLimitExceeded("too many mines"),
    ):
        response = test_client.post(
            "/mines/search/index/bulk",
            json={"mine_guids": [str(uuid4())], "dry_run": False},
            headers=auth_headers["full_auth_header"],
        )

    assert response.status_code == 422


def test_bulk_start_returns_accepted_batch(test_client, auth_headers):
    expected = {
        "bulk_batch_id": str(uuid4()),
        "run_ids": [str(uuid4())],
        "skipped": [],
    }
    with patch(FEATURE_FLAG_PATCH, return_value=True), patch.object(
        MineSearchBulkService,
        "start_bulk",
        return_value=expected,
    ) as start_bulk:
        response = test_client.post(
            "/mines/search/index/bulk",
            json={"mine_guids": [str(uuid4())], "dry_run": False},
            headers=auth_headers["full_auth_header"],
        )

    assert response.status_code == 202
    assert response.json == expected
    start_bulk.assert_called_once()


def test_bulk_run_list_and_mine_picker_are_feature_gated(test_client, auth_headers):
    with patch(FEATURE_FLAG_PATCH, return_value=True), patch.object(
        MineSearchBulkService,
        "get_runs",
        return_value={"runs": [], "page": 1, "per_page": 25, "total": 0},
    ) as get_runs, patch.object(
        MineSearchBulkService,
        "get_mine_picker",
        return_value={"mines": [], "page": 1, "per_page": 25, "total": 0},
    ) as get_mines:
        runs_response = test_client.get(
            "/mines/search/index/runs?page=1&per_page=25",
            headers=auth_headers["full_auth_header"],
        )
        mines_response = test_client.get(
            "/mines/search/index/mine-picker?q=mine&major_mine_ind=true"
            "&mine_guid=3978b722-0416-4f3d-b8c1-f587f77a90e3",
            headers=auth_headers["full_auth_header"],
        )
        filtered_runs_response = test_client.get(
            "/mines/search/index/runs?page=1&per_page=25"
            "&mine_guid=3978b722-0416-4f3d-b8c1-f587f77a90e3",
            headers=auth_headers["full_auth_header"],
        )

    assert runs_response.status_code == 200
    assert mines_response.status_code == 200
    assert filtered_runs_response.status_code == 200
    get_runs.assert_has_calls(
        [
            call(None, None, 1, 25, None),
            call(None, None, 1, 25, "3978b722-0416-4f3d-b8c1-f587f77a90e3"),
        ]
    )
    get_mines.assert_called_once_with(
        "mine", None, True, None, 1, 25, "3978b722-0416-4f3d-b8c1-f587f77a90e3"
    )


def test_bulk_run_list_can_filter_by_mine_guid():
    mine_guid = uuid4()
    query = Mock()
    query.filter_by.return_value = query
    query.order_by.return_value = query
    query.offset.return_value = query
    query.limit.return_value = query
    query.count.return_value = 0
    query.all.return_value = []

    with patch.object(MineDocumentIndexRun, "query", query):
        result = MineSearchBulkService.get_runs(None, None, 1, 10, str(mine_guid))

    assert result["runs"] == []
    query.filter_by.assert_called_once_with(mine_guid=mine_guid)


def test_failed_bulk_run_can_be_cancelled_or_retried_via_run_resources(
    test_client, auth_headers
):
    run_id = str(uuid4())
    with patch(FEATURE_FLAG_PATCH, return_value=True), patch.object(
        MineSearchBulkService,
        "cancel_run",
        return_value={"status": "cancelled"},
    ) as cancel, patch.object(
        MineSearchBulkService,
        "retry_run",
        return_value={"run_id": str(uuid4()), "status": "running"},
    ) as retry:
        cancel_response = test_client.delete(
            f"/mines/search/index/runs/{run_id}",
            headers=auth_headers["full_auth_header"],
        )
        retry_response = test_client.post(
            f"/mines/search/index/runs/{run_id}/retry",
            headers=auth_headers["full_auth_header"],
        )

    assert cancel_response.status_code == 200
    assert retry_response.status_code == 202
    cancel.assert_called_once_with(run_id)
    retry.assert_called_once_with(run_id)


def test_bulk_start_skips_conflicting_mines(monkeypatch):
    batch_mines = [
        type("MineStub", (), {"mine_guid": uuid4()})(),
        type("MineStub", (), {"mine_guid": uuid4()})(),
    ]
    monkeypatch.setattr(
        MineSearchBulkService,
        "_select_bulk_mines",
        lambda *_args: batch_mines,
    )
    with patch(
        "app.api.mines.search.bulk_service.MineSearchService.start_indexing",
        side_effect=[
            {"run_id": "queued-run"},
            Conflict("Indexing is already running for this mine."),
        ],
    ) as start_indexing:
        result = MineSearchBulkService.start_bulk(
            None,
            {},
            ["mine_document"],
            "changed",
        )

    assert result["run_ids"] == ["queued-run"]
    assert result["skipped"] == [
        {
            "mine_guid": str(batch_mines[1].mine_guid),
            "reason": "Indexing is already running for this mine.",
        }
    ]
    assert start_indexing.call_count == 2


def test_run_details_return_document_outcomes(test_client, auth_headers):
    run_id = str(uuid4())
    expected = {"run_id": run_id, "documents": [
        {"document_name": "missing.pdf", "status": "error", "error_message": "404"},
    ]}
    with patch(FEATURE_FLAG_PATCH, return_value=True), patch.object(
        MineSearchBulkService, "get_run", return_value=expected,
    ) as get_run:
        response = test_client.get(
            f"/mines/search/index/runs/{run_id}",
            headers=auth_headers["full_auth_header"],
        )
    assert response.status_code == 200
    assert response.json == expected
    get_run.assert_called_once_with(run_id)


def test_run_details_require_view_all_role(test_client, auth_headers):
    response = test_client.get(
        f"/mines/search/index/runs/{uuid4()}",
        headers=auth_headers["base_auth_header"],
    )
    assert response.status_code == 403


def test_bulk_source_types_reject_empty_or_unknown_values():
    with pytest.raises(ValueError):
        MineSearchBulkService._source_types([])
    with pytest.raises(ValueError):
        MineSearchBulkService._source_types(["unknown"])


def test_bulk_selection_rejects_more_than_the_configured_limit(monkeypatch):
    query = type(
        "QueryStub",
        (),
        {"limit": lambda self, _limit: self, "all": lambda self: [object()] * 3},
    )()
    monkeypatch.setattr(Config, "MINE_SEARCH_MAX_BULK_MINES", 2)
    monkeypatch.setattr(
        MineSearchBulkService,
        "_mine_query",
        lambda *_args: query,
    )

    with pytest.raises(BulkLimitExceeded):
        MineSearchBulkService._select_bulk_mines(None, {})


def test_bulk_dry_run_counts_selection_and_discloses_unavailable_cost(monkeypatch):
    mine_guid = uuid4()
    monkeypatch.setattr(
        MineSearchBulkService,
        "_select_bulk_mines",
        lambda *_args: [SimpleNamespace(mine_guid=mine_guid)],
    )
    monkeypatch.setattr(
        MineSearchBulkService,
        "_counts",
        lambda *_args: {"doc_count": 4, "record_count": 3},
    )

    result = MineSearchBulkService.dry_run(None, {}, ["mine_document"], "changed")

    assert result["totals"] == {"doc_count": 4, "record_count": 3}
    assert result["cost_estimate"]["available"] is False


def test_bulk_retry_reuses_run_settings():
    run = SimpleNamespace(
        status="error",
        bulk_batch_id=uuid4(),
        mine_guid=uuid4(),
        source_types=["mine_document"],
        mode="full",
        mine_document_index_run_id=uuid4(),
    )
    with patch.object(MineSearchBulkService, "_get_run", return_value=run), patch.object(
        MineDocumentIndexRun,
        "get_latest_by_mine_guid",
        return_value=run,
    ), patch(
        "app.api.mines.search.bulk_service.MineSearchService.start_indexing",
        return_value={"run_id": "retry-run", "status": "running"},
    ) as start_indexing:
        result = MineSearchBulkService.retry_run(str(run.mine_document_index_run_id))

    assert result["run_id"] == "retry-run"
    start_indexing.assert_called_once_with(
        str(run.mine_guid),
        source_types=run.source_types,
        mode=run.mode,
        trigger_type="bulk",
        bulk_batch_id=run.bulk_batch_id,
    )


def test_bulk_retry_rejects_non_bulk_or_non_failed_runs():
    run = SimpleNamespace(status="success", bulk_batch_id=uuid4())
    with patch.object(MineSearchBulkService, "_get_run", return_value=run):
        with pytest.raises(Conflict):
            MineSearchBulkService.retry_run(str(uuid4()))
