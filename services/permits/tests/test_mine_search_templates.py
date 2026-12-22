import json
from pathlib import Path

import pytest
import yaml

from app.pipelines.mine_search import record_templates
from app.pipelines.mine_search.record_templates import (
    RecordTemplateError,
    build_records,
    load_templates,
    record_indexes,
    source_types,
)
from tests.mine_search_samples import SAMPLES

GOLDEN = json.loads((Path(__file__).parent / "golden" / "mine_search_records.json").read_text())
KEYS = ("mine_guid", "source_type", "record_id", "source_guid", "source_label", "text", "deleted")


@pytest.mark.parametrize("index", sorted(SAMPLES))
def test_templates_render_golden_records(index):
    records = sorted(
        ({k: r[k] for k in KEYS} for r in build_records(index, SAMPLES[index])),
        key=lambda r: (r["mine_guid"], r["source_type"], r["record_id"]),
    )
    assert records == GOLDEN[index]


def test_every_template_index_has_a_sample_and_source_types_are_listed():
    assert set(record_indexes()) == set(SAMPLES)
    assert "permit_condition" in source_types()


def test_content_hash_follows_rendered_content_only():
    doc = json.loads(json.dumps(SAMPLES["explosives_permits"]))
    before = build_records("explosives_permits", doc)[0]["content_hash"]
    doc["_meta"] = {"relationships": {"x": [1]}}
    assert build_records("explosives_permits", doc)[0]["content_hash"] == before
    doc["description"] = "Changed"
    assert build_records("explosives_permits", doc)[0]["content_hash"] != before


def test_deleted_record_has_no_text():
    doc = {**SAMPLES["explosives_permits"], "deleted_ind": True}
    record = build_records("explosives_permits", doc)[0]
    assert record["deleted"] and record["text"] == ""


def test_unknown_index_is_rejected():
    with pytest.raises(ValueError):
        build_records("documents", {})


def test_invalid_template_reports_file_and_record(tmp_path, monkeypatch):
    (tmp_path / "bad.yaml").write_text(
        yaml.safe_dump({"index": "x", "records": [{"source_type": "t", "type_label": "T", "id": "{{", "mine_guid": "m"}]})
    )
    monkeypatch.setattr(record_templates, "TEMPLATE_DIR", tmp_path)
    load_templates.cache_clear()
    try:
        with pytest.raises(RecordTemplateError, match=r"bad.yaml.*\(t\)"):
            load_templates()
    finally:
        load_templates.cache_clear()


def test_template_indexes_match_pgsync_schema_flags():
    schema_path = Path(__file__).resolve().parents[2] / "pgsync" / "schema.json"
    if not schema_path.exists():
        pytest.skip("pgsync schema is not available in this environment")
    flagged = {e["index"] for e in json.loads(schema_path.read_text()) if e.get("mine_search")}
    assert flagged == set(record_indexes())
