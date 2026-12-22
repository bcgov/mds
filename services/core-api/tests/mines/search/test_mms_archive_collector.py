from types import SimpleNamespace
from unittest.mock import patch

from app.api.mines.search.collectors.mms_archive_collector import MmsArchiveCollector
from app.api.mines.search.collectors.registry import get_file_collector

MINE_GUID = "3978b722-0416-4f3d-b8c1-f587f77a90e3"


def _entry(guid, path):
    return {
        "document_guid": guid,
        "file_display_name": path.split("/")[-1],
        "path_display_name": path,
        "last_modified": "2020-05-01T10:00:00+00:00",
    }


def test_collects_indexable_archive_documents():
    entries = [
        _entry("g1", "1990/report.pdf"),
        _entry("g2", "gis/shape.shp"),
        _entry("g3", "a/.DS_Store"),
    ]
    entries[0]["last_modified"] = "2020-05-01T10:00:00.381000"
    with patch(
        "app.api.mines.search.collectors.mms_archive_collector.Mine.find_by_mine_guid",
        return_value=SimpleNamespace(mine_no="0100001"),
    ), patch(
        "app.api.mines.search.collectors.mms_archive_collector.DocumentManagerService.register_mms_archive",
        return_value=entries,
    ) as register:
        items = MmsArchiveCollector.collect(MINE_GUID)

    register.assert_called_once_with("0100001")
    assert [i["document_manager_guid"] for i in items] == ["g1"]
    assert items[0]["document_name"] == "1990/report.pdf"
    assert items[0]["submitted_date"] == "2020-05-01T10:00:00.381000+00:00"
    assert items[0]["source_type"] == "mms_archive"
    assert items[0]["submitted_date"].endswith("+00:00")


def test_registered_and_unknown_mine_returns_nothing():
    assert get_file_collector("mms_archive") is MmsArchiveCollector
    with patch(
        "app.api.mines.search.collectors.mms_archive_collector.Mine.find_by_mine_guid",
        return_value=None,
    ):
        assert MmsArchiveCollector.collect(MINE_GUID) == []
