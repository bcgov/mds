import json
from unittest.mock import MagicMock

from app.pipelines.mine_search.record_templates import build_records
from app.tasks import tasks

MINE = "11111111-1111-1111-1111-111111111111"
AMENDMENT = {
    "permit_amendment_id": 7,
    "permit_amendment_guid": "a-guid",
    "mine_guid": MINE,
    "permit": {"permit_id": 1, "permit_no": "P-1"},
    "mine": {"mine_guid": MINE, "mine_name": "Mine A", "mine_no": "1"},
    "conditions": [
        {"permit_condition_id": 1, "permit_condition_guid": "c1", "condition": "A", "display_order": 1, "step": "1"},
        {
            "permit_condition_id": 2,
            "permit_condition_guid": "c2",
            "condition": "B",
            "display_order": 1,
            "step": "a",
            "parent_permit_condition_id": 1,
        },
    ],
}


def _setup(monkeypatch, previous, indexed):
    redis = MagicMock()
    redis.set.return_value = True
    redis.getdel.return_value = json.dumps(AMENDMENT)
    redis.smembers.return_value = previous
    monkeypatch.setattr(tasks, "_record_hash_redis", redis)
    monkeypatch.setattr(tasks, "now_document_search_search_client", MagicMock())
    monkeypatch.setattr(tasks, "_indexed_record_hashes", lambda guid, keys: indexed)
    index = MagicMock(return_value={})
    delete = MagicMock(return_value=2)
    monkeypatch.setattr(tasks, "_index_record_items", index)
    monkeypatch.setattr(tasks, "delete_record_chunks", delete)
    return index, delete


def test_sync_skips_unchanged_and_deletes_removed(monkeypatch):
    items = build_records("permit_amendments", AMENDMENT)
    indexed = {(i["source_type"], i["record_id"]): i["content_hash"] for i in items}
    index, delete = _setup(monkeypatch, {f"{MINE}|permit_condition|gone"}, indexed)
    result = tasks.sync_record_document.apply(args=["permit_amendments", "7"]).get()
    index.assert_not_called()
    delete.assert_called_once()
    assert delete.call_args.args[1:] == (MINE, "permit_condition", "gone")
    assert result["indexed"] == 0


def test_sync_indexes_changed_records(monkeypatch):
    index, delete = _setup(monkeypatch, set(), {})
    result = tasks.sync_record_document.apply(args=["permit_amendments", "7"]).get()
    assert result["indexed"] == 3
    index.assert_called_once()
    delete.assert_not_called()


def test_sync_delete_removes_all_owned_records(monkeypatch):
    index, delete = _setup(
        monkeypatch, {f"{MINE}|permit_amendment|7", f"{MINE}|permit_condition|1"}, {}
    )
    tasks.sync_record_document.apply(args=["permit_amendments", "7", True]).get()
    assert delete.call_count == 2
    index.assert_not_called()
