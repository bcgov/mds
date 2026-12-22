import tiktoken
from app.pipelines.mine_search.record_indexing import (
    build_record_chunks,
    split_record_text,
)

MINE_GUID = "3978b722-0416-4f3d-b8c1-f587f77a90e3"


def test_record_text_splits_at_token_boundaries():
    text = "permit condition " * 100
    chunks = split_record_text(text, max_tokens=25)
    encoding = tiktoken.get_encoding("cl100k_base")

    assert len(chunks) > 1
    assert "".join(chunks) == text
    assert all(len(encoding.encode(chunk)) <= 25 for chunk in chunks)


def test_record_chunks_have_stable_ids_and_search_metadata():
    item = {
        "mine_guid": MINE_GUID,
        "source_type": "permit",
        "record_id": "42",
        "source_guid": "permit-guid",
        "source_label": "Permit M-42",
        "as_of": "2026-12-16T10:00:00+00:00",
        "content_hash": "content-hash",
        "text": "permit " * 6001,
        "deleted": False,
    }

    chunks = build_record_chunks(item)

    assert len(chunks) > 1
    assert chunks == build_record_chunks(item)
    assert all(chunk["mine_guid"] == MINE_GUID for chunk in chunks)
    assert all(chunk["record_id"] == "42" for chunk in chunks)
    assert all(chunk["source_guid"] == "permit-guid" for chunk in chunks)
    assert all(chunk["as_of"] == item["as_of"] for chunk in chunks)
    assert len({chunk["id"] for chunk in chunks}) == len(chunks)
