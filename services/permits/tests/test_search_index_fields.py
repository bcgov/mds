from app.pipelines.document_search.search_index_fields import fields


def test_search_index_includes_mine_record_metadata_fields():
    fields_by_name = {field.name: field for field in fields}

    assert {
        "source_type",
        "source_guid",
        "source_label",
        "record_id",
        "as_of",
        "content_hash",
    }.issubset(fields_by_name)
    assert fields_by_name["now_application_guid"].key is not True
    assert fields_by_name["mine_guid"].filterable is True
    assert fields_by_name["source_type"].filterable is True
    assert fields_by_name["source_label"].searchable is True
