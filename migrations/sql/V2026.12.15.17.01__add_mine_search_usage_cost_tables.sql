CREATE TABLE mine_search_cost_rate (
    meter VARCHAR(32) NOT NULL
        CHECK (meter IN ('di_pages', 'embedding_tokens', 'llm_input_tokens', 'llm_output_tokens')),
    model VARCHAR(128) NOT NULL,
    unit_price_usd NUMERIC(18, 12) NOT NULL CHECK (unit_price_usd >= 0),
    effective_from TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    PRIMARY KEY (meter, model, effective_from)
);

CREATE TABLE mine_document_index_usage (
    usage_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID REFERENCES mine_document_index_run(mine_document_index_run_id),
    mine_guid UUID NOT NULL REFERENCES mine(mine_guid) ON DELETE CASCADE,
    source_type VARCHAR(64),
    item_key VARCHAR(512),
    meter VARCHAR(32) NOT NULL
        CHECK (meter IN ('di_pages', 'embedding_tokens', 'llm_input_tokens', 'llm_output_tokens')),
    model VARCHAR(128) NOT NULL,
    quantity NUMERIC(18, 6) NOT NULL CHECK (quantity >= 0),
    unit_price_usd NUMERIC(18, 12) NOT NULL CHECK (unit_price_usd >= 0),
    cost_usd NUMERIC(18, 12) NOT NULL CHECK (cost_usd >= 0),
    phase VARCHAR(16) NOT NULL CHECK (phase IN ('index', 'query')),
    user_id VARCHAR(255) NOT NULL,
    recorded_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT now(),
    CHECK (
        (phase = 'index' AND run_id IS NOT NULL AND source_type IS NOT NULL AND item_key IS NOT NULL)
        OR (phase = 'query' AND run_id IS NULL)
    )
);

CREATE INDEX mine_document_index_usage_run_idx ON mine_document_index_usage (run_id);
CREATE INDEX mine_document_index_usage_mine_recorded_idx
    ON mine_document_index_usage (mine_guid, recorded_at);
CREATE INDEX mine_document_index_usage_user_recorded_idx
    ON mine_document_index_usage (user_id, recorded_at);
