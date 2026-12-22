import json
from types import SimpleNamespace
from unittest.mock import patch

from app.api.mines.search.mine_search_service import MineSearchService

MINE_GUID = "3978b722-0416-4f3d-b8c1-f587f77a90e3"
FOREIGN_MINE_GUID = "74b59058-4be8-4efb-9a4f-2d991e4e63a2"


def _event(name, payload):
    return SimpleNamespace(
        event=name,
        data=json.dumps(payload),
        id=None,
        retry=None,
    )


def _decode_events(chunks):
    decoded = []
    for chunk in chunks:
        lines = chunk.decode("utf-8").splitlines()
        decoded.append(
            (
                next(line[7:] for line in lines if line.startswith("event: ")),
                json.loads(next(line[6:] for line in lines if line.startswith("data: "))),
            )
        )
    return decoded


def test_search_drops_foreign_hits_and_does_not_forward_answer(app):
    events = [
        _event(
            "documents",
            {
                "documents": [
                    {"id": "safe", "meta": {"mine_guid": MINE_GUID, "source_type": "report"}},
                    {
                        "id": "foreign",
                        "meta": {"mine_guid": FOREIGN_MINE_GUID, "source_type": "report"},
                    },
                ],
                "facets": {"source_type": [{"value": "report", "count": 2}]},
            },
        ),
        _event(
            "prompt",
            {
                "answer_markdown": "Answer based on both sources.",
                "source_counts": {"report": 2},
                "citations": [{"n": 1, "mine_guid": MINE_GUID}],
            },
        ),
        _event("ai_complete", {}),
    ]
    response = SimpleNamespace(close=lambda: None)

    with app.app_context(), patch(
        "app.api.mines.search.mine_search_service.SSEClient",
        return_value=SimpleNamespace(events=lambda: iter(events)),
    ):
        chunks = list(MineSearchService()._enrich_and_scope_search(response, MINE_GUID))

    decoded = _decode_events(chunks)
    assert [name for name, _ in decoded] == ["documents", "error"]
    assert [doc["id"] for doc in decoded[0][1]["documents"]] == ["safe"]
    assert decoded[0][1]["facets"] is None


def test_search_recomputes_source_counts_from_scoped_documents(app):
    events = [
        _event(
            "documents",
            {
                "documents": [
                    {
                        "id": "safe",
                        "meta": {
                            "mine_guid": MINE_GUID,
                            "source_type": "report",
                            "source_guid": "report-1",
                        },
                    }
                ]
            },
        ),
        _event(
            "prompt",
            {
                "answer_markdown": "Answer [1].",
                "source_counts": {"foreign_type": 9},
                "citations": [{"n": 1, "mine_guid": MINE_GUID}],
            },
        ),
    ]
    response = SimpleNamespace(close=lambda: None)

    with app.app_context(), patch(
        "app.api.mines.search.mine_search_service.SSEClient",
        return_value=SimpleNamespace(events=lambda: iter(events)),
    ):
        chunks = list(MineSearchService()._enrich_and_scope_search(response, MINE_GUID))

    decoded = _decode_events(chunks)
    assert decoded[1][1]["source_counts"] == {"report": 1}
    assert decoded[1][1]["citations"] == [{"n": 1, "mine_guid": MINE_GUID}]
