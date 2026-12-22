ALTER TABLE mine_document_index_run
    ADD COLUMN document_results JSONB;

ALTER TABLE mine_document_index_run
    DROP CONSTRAINT mine_document_index_run_status_check,
    ADD CONSTRAINT mine_document_index_run_status_check
        CHECK (status IN ('running', 'success', 'partial', 'error', 'cancelled'));
