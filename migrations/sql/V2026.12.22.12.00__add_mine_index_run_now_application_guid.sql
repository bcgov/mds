ALTER TABLE mine_document_index_run
    ADD COLUMN now_application_guid UUID;

CREATE INDEX mine_document_index_run_now_application_guid_idx
    ON mine_document_index_run (mine_guid, now_application_guid);
