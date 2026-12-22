CREATE TABLE mine_document_index_run (
    mine_document_index_run_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    mine_guid UUID NOT NULL REFERENCES mine(mine_guid) ON DELETE CASCADE,
    status VARCHAR(32) NOT NULL CHECK (status IN ('running', 'success', 'error', 'cancelled')),
    source_types TEXT[] NOT NULL,
    mode VARCHAR(16) NOT NULL CHECK (mode IN ('changed', 'full')),
    trigger_type VARCHAR(16) NOT NULL CHECK (trigger_type IN ('manual', 'bulk', 'scheduled')),
    document_count INTEGER NOT NULL DEFAULT 0,
    record_count INTEGER NOT NULL DEFAULT 0,
    items_processed INTEGER NOT NULL DEFAULT 0,
    error_count INTEGER NOT NULL DEFAULT 0,
    error_message VARCHAR,
    last_run_start TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT now(),
    last_run_end TIMESTAMP WITHOUT TIME ZONE,
    core_status_task_id VARCHAR(255),
    bulk_batch_id UUID,
    create_user VARCHAR(60) NOT NULL,
    create_timestamp TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT now(),
    update_user VARCHAR(60) NOT NULL,
    update_timestamp TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT now()
);

CREATE INDEX mine_document_index_run_mine_created_idx
    ON mine_document_index_run (mine_guid, create_timestamp DESC);
CREATE INDEX mine_document_index_run_bulk_batch_idx
    ON mine_document_index_run (bulk_batch_id);

CREATE TABLE mine_document_index_source (
    mine_guid UUID NOT NULL REFERENCES mine(mine_guid) ON DELETE CASCADE,
    source_type VARCHAR(64) NOT NULL,
    last_indexed TIMESTAMP WITHOUT TIME ZONE,
    records_as_of TIMESTAMP WITHOUT TIME ZONE,
    indexed_count INTEGER NOT NULL DEFAULT 0,
    last_run_id UUID REFERENCES mine_document_index_run(mine_document_index_run_id)
        ON DELETE SET NULL,
    PRIMARY KEY (mine_guid, source_type)
);

CREATE TABLE mine_document_index_item (
    mine_guid UUID NOT NULL REFERENCES mine(mine_guid) ON DELETE CASCADE,
    source_type VARCHAR(64) NOT NULL,
    item_key VARCHAR(512) NOT NULL,
    content_hash VARCHAR(128) NOT NULL,
    indexed_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT now(),
    chunk_count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (mine_guid, source_type, item_key)
);
