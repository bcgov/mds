from unittest.mock import patch
from uuid import uuid4

import pytest

from app.api.mines.search.collectors.registry import FILE_COLLECTORS
from app.api.mines.search.resources.mine_search_resource import (
    _enforce_search_rate_limit,
)
from app.config import Config
from app.extensions import cache
from tests.factories import MineFactory
from werkzeug.exceptions import TooManyRequests


FEATURE_FLAG_PATCH = (
    "app.api.mines.search.resources.mine_search_resource.is_feature_enabled"
)


def test_search_requires_authentication(test_client):
    response = test_client.post("/mines/00000000-0000-0000-0000-000000000001/search", json={"query": "permit"})

    assert response.status_code == 401


def test_search_requires_view_all_role(test_client, auth_headers):
    response = test_client.post(
        "/mines/00000000-0000-0000-0000-000000000001/search",
        json={"query": "permit"},
        headers=auth_headers["base_auth_header"],
    )

    assert response.status_code == 403


@pytest.mark.parametrize("source_type", FILE_COLLECTORS)
def test_index_requires_view_all_for_each_source_type(
    test_client, auth_headers, source_type
):
    response = test_client.post(
        f"/mines/{uuid4()}/search/index",
        json={"source_types": [source_type]},
        headers=auth_headers["base_auth_header"],
    )

    assert response.status_code == 403


def test_search_requires_feature_flag(test_client, auth_headers):
    mine = MineFactory()
    with patch(FEATURE_FLAG_PATCH, return_value=False):
        response = test_client.post(
            f"/mines/{mine.mine_guid}/search",
            json={"query": "permit"},
            headers=auth_headers["full_auth_header"],
        )

    assert response.status_code == 403


def test_search_returns_not_found_for_unknown_mine(test_client, auth_headers):
    with patch(FEATURE_FLAG_PATCH, return_value=True):
        response = test_client.post(
            f"/mines/{uuid4()}/search",
            json={"query": "permit"},
            headers=auth_headers["full_auth_header"],
        )

    assert response.status_code == 404


def test_search_streams_mine_scoped_query(test_client, auth_headers):
    mine = MineFactory()
    with patch(FEATURE_FLAG_PATCH, return_value=True), patch(
        "app.api.mines.search.resources.mine_search_resource.MineSearchService.search",
        return_value=[b"event: documents\ndata: {\"documents\": []}\n\n"],
    ) as search:
        response = test_client.post(
            f"/mines/{mine.mine_guid}/search",
            json={"query": "  permit status  "},
            headers=auth_headers["full_auth_header"],
        )

    assert response.status_code == 200
    assert response.mimetype == "text/event-stream"
    search.assert_called_once_with(str(mine.mine_guid), {"query": "permit status"})


def test_search_rejects_queries_over_the_limit(test_client, auth_headers):
    mine = MineFactory()
    with patch(FEATURE_FLAG_PATCH, return_value=True), patch(
        "app.api.mines.search.resources.mine_search_resource.MineSearchService.search"
    ) as search:
        response = test_client.post(
            f"/mines/{mine.mine_guid}/search",
            json={"query": "x" * 501},
            headers=auth_headers["full_auth_header"],
        )

    assert response.status_code == 400
    search.assert_not_called()


def test_search_accepts_a_500_character_trimmed_query(test_client, auth_headers):
    mine = MineFactory()
    with patch(FEATURE_FLAG_PATCH, return_value=True), patch(
        "app.api.mines.search.resources.mine_search_resource._enforce_search_rate_limit"
    ), patch(
        "app.api.mines.search.resources.mine_search_resource.MineSearchService.search",
        return_value=[],
    ) as search:
        response = test_client.post(
            f"/mines/{mine.mine_guid}/search",
            json={"query": f" {'x' * 500} "},
            headers=auth_headers["full_auth_header"],
        )

    assert response.status_code == 200
    search.assert_called_once_with(str(mine.mine_guid), {"query": "x" * 500})


def test_search_rate_limit_is_per_user(app, monkeypatch):
    monkeypatch.setattr(Config, "MINE_SEARCH_REQUESTS_PER_MINUTE", 1)
    with app.app_context():
        cache.clear()
        _enforce_search_rate_limit("rate-limit-test-user", "mine-guid")
        with pytest.raises(TooManyRequests):
            _enforce_search_rate_limit("rate-limit-test-user", "mine-guid")
        _enforce_search_rate_limit("another-rate-limit-test-user", "mine-guid")


def test_get_index_status_returns_permits_status(test_client, auth_headers):
    mine = MineFactory()
    with patch(FEATURE_FLAG_PATCH, return_value=True), patch(
        "app.api.mines.search.resources.mine_search_resource.MineSearchService.get_index_status",
        return_value={"status": "never_run", "items_processed": 0},
    ) as get_status:
        response = test_client.get(
            f"/mines/{mine.mine_guid}/search/index/status",
            headers=auth_headers["full_auth_header"],
        )

    assert response.status_code == 200
    assert response.json["status"] == "never_run"
    get_status.assert_called_once_with(str(mine.mine_guid))


def test_get_sources_requires_authentication_and_view_all_role(test_client, auth_headers):
    mine = MineFactory()
    url = f"/mines/{mine.mine_guid}/search/sources"

    assert test_client.get(url).status_code == 401
    assert (
        test_client.get(url, headers=auth_headers["base_auth_header"]).status_code
        == 403
    )


def test_get_sources_returns_registered_sources(test_client, auth_headers):
    mine = MineFactory()
    expected_sources = [
        {
            "source_type": "now_application",
            "label": "Notice of Work application documents",
            "kind": "document",
            "count": 2,
            "last_indexed": None,
            "records_as_of": None,
            "status": "never_run",
        }
    ]
    with patch(FEATURE_FLAG_PATCH, return_value=True), patch(
        "app.api.mines.search.resources.mine_search_resource.MineSearchService.get_sources",
        return_value=expected_sources,
    ) as get_sources:
        response = test_client.get(
            f"/mines/{mine.mine_guid}/search/sources",
            headers=auth_headers["full_auth_header"],
        )

    assert response.status_code == 200
    assert response.json == expected_sources
    get_sources.assert_called_once_with(str(mine.mine_guid))


def test_start_indexing_returns_accepted_run(test_client, auth_headers):
    mine = MineFactory()
    expected = {"run_id": str(uuid4()), "status": "running"}
    with patch(FEATURE_FLAG_PATCH, return_value=True), patch(
        "app.api.mines.search.resources.mine_search_resource.MineSearchService.start_indexing",
        return_value=expected,
    ) as start_indexing:
        response = test_client.post(
            f"/mines/{mine.mine_guid}/search/index",
            json={"source_types": ["now_application"], "mode": "full"},
            headers=auth_headers["full_auth_header"],
        )

    assert response.status_code == 202
    assert response.json == expected
    start_indexing.assert_called_once_with(
        str(mine.mine_guid),
        source_types=["now_application"],
        mode="full",
    )


def test_start_indexing_rejects_invalid_mode(test_client, auth_headers):
    mine = MineFactory()
    with patch(FEATURE_FLAG_PATCH, return_value=True), patch(
        "app.api.mines.search.resources.mine_search_resource.MineSearchService.start_indexing"
    ) as start_indexing:
        response = test_client.post(
            f"/mines/{mine.mine_guid}/search/index",
            json={"mode": "incremental"},
            headers=auth_headers["full_auth_header"],
        )

    assert response.status_code == 400
    start_indexing.assert_not_called()


def test_cancel_indexing_returns_cancelled_status(test_client, auth_headers):
    mine = MineFactory()
    with patch(FEATURE_FLAG_PATCH, return_value=True), patch(
        "app.api.mines.search.resources.mine_search_resource.MineSearchService.cancel_indexing",
        return_value={"status": "cancelled"},
    ) as cancel_indexing:
        response = test_client.delete(
            f"/mines/{mine.mine_guid}/search/index",
            headers=auth_headers["full_auth_header"],
        )

    assert response.status_code == 200
    assert response.json == {"status": "cancelled"}
    cancel_indexing.assert_called_once_with(str(mine.mine_guid))
