"""
Shared indexing components and helpers for NoW application document indexing.

This module acts as a stable facade for the indexing pipeline and keeps the
existing imports/patch points used by tasks and tests. Heavy logic is split into
focused modules so each indexing stage is easier to reason about and evolve.
"""

import logging
from typing import List, Optional

from app.pipelines.document_search.components.document_chunker import (
    DocumentChunker,
    DocumentChunkMetadata,
)
from app.pipelines.document_search.config import config
from app.pipelines.document_search.indexing_haystack_pipeline import (
    create_document_indexing_pipeline,
)
from app.pipelines.permit_condition_extraction.components.azure_document_intelligence_converter import (
    AzureDocumentIntelligenceConverter,
)
from azure.search.documents import SearchClient
from openai import AzureOpenAI

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Batch sizes
# ---------------------------------------------------------------------------

# Azure OpenAI embeddings API: up to 2048 items per request.
EMBED_BATCH_SIZE = 100
# Azure Search upload_documents: up to 1000 documents per batch.
# Kept at 100 (vs the 1000 max) so the push phase emits frequent enough progress
# updates for the status endpoint to reflect meaningful movement.
PUSH_BATCH_SIZE = 100

# ---------------------------------------------------------------------------
# Shared singleton components
# ---------------------------------------------------------------------------

document_intelligence = AzureDocumentIntelligenceConverter(
    endpoint=config.document_intelligence.endpoint,
    api_key=config.document_intelligence.api_key.resolve_value(),
    api_version=config.document_intelligence.api_version,
)

chunker = DocumentChunker()

# Used exclusively for batch embedding during indexing.
openai_client = AzureOpenAI(
    azure_endpoint=config.openai.endpoint.resolve_value(),
    api_key=config.openai.api_key.resolve_value(),
    api_version=config.openai.api_version,
    default_headers={"Authorization": f"Bearer {config.openai.api_key.resolve_value()}"},
)

# Re-export for convenience so callers only need to import from this module.
__all__ = [
    'DocumentChunkMetadata',
    'document_intelligence',
    'chunker',
    'openai_client',
    'delete_document_chunks',
    'delete_record_chunks',
    'embed_chunks',
    'push_to_index',
    'extract_and_chunk_file',
    'EMBED_BATCH_SIZE',
    'PUSH_BATCH_SIZE',
]


# ---------------------------------------------------------------------------
# Pipeline stages (Haystack-style: extract -> transform -> enrich -> index)
# ---------------------------------------------------------------------------

def delete_document_chunks(
    search_client: SearchClient,
    document_manager_guid: str,
    scope_field: Optional[str] = None,
    scope_guid: Optional[str] = None,
) -> int:
    """
    Deletes all indexed chunks for a given document_manager_guid before re-indexing.

    The chunk-count can change between runs (e.g. the plain-text fix produces fewer
    chunks than the old JSON-encoded content did), so overwriting by ID alone leaves
    stale orphan chunks in the index. Deleting first guarantees a clean slate.

    Paginates in batches of 500 to handle large documents safely.
    """
    filter_expression = f"document_manager_guid eq '{document_manager_guid}'"
    if scope_field and scope_guid:
        if scope_field not in {"mine_guid", "now_application_guid"}:
            raise ValueError(f"Unsupported index scope field: {scope_field}")
        filter_expression = f"{filter_expression} and {scope_field} eq '{scope_guid}'"

    deleted = 0
    while True:
        results = search_client.search(
            search_text='*',
            filter=filter_expression,
            select=['id'],
            top=500,
        )
        ids = [{'id': r['id']} for r in results]
        if not ids:
            break
        delete_results = search_client.delete_documents(documents=ids)
        deleted += sum(1 for r in delete_results if r.succeeded)

    if deleted:
        logger.info('Deleted %d stale chunks for document %s', deleted, document_manager_guid)
    return deleted


def delete_record_chunks(
    search_client: SearchClient,
    mine_guid: str,
    source_type: str,
    record_id: str,
    keep_ids: Optional[set[str]] = None,
) -> int:
    def escape(value: str) -> str:
        return value.replace("'", "''")

    filter_expression = (
        f"mine_guid eq '{escape(mine_guid)}' and "
        f"source_type eq '{escape(source_type)}' and "
        f"record_id eq '{escape(record_id)}'"
    )
    existing_ids = [
        result["id"]
        for result in search_client.search(
            search_text="*",
            filter=filter_expression,
            select=["id"],
        )
    ]
    keep_ids = keep_ids or set()
    stale_ids = [
        {"id": document_id}
        for document_id in existing_ids
        if document_id not in keep_ids
    ]
    deleted = 0
    for start in range(0, len(stale_ids), 500):
        batch = stale_ids[start : start + 500]
        results = search_client.delete_documents(documents=batch)
        succeeded = sum(1 for result in results if result.succeeded)
        if succeeded != len(batch):
            raise RuntimeError(
                f"Failed to delete {len(batch) - succeeded} mine-search record chunks."
            )
        deleted += succeeded
    return deleted


def embed_chunks(chunks: List[dict], on_progress=None, on_usage=None) -> List[dict]:
    """
    Generates embeddings for all chunks and attaches them in-place.
    Batches calls to stay within Azure OpenAI request limits.
    Returns the same list with an 'embedding' key added to each dict.

    *on_progress(done, total)* is called after each batch if provided.
    """
    grouped_chunks = {}
    if on_usage:
        for chunk in chunks:
            source_type = chunk.get('source_type')
            item_guid = chunk.get('record_id') or chunk.get('document_manager_guid')
            if not source_type or not item_guid:
                raise ValueError("Usage tracking requires source_type and a record or document identifier")
            item_key = (
                f'{source_type}:record:{item_guid}'
                if chunk.get('record_id')
                else f'{source_type}:{item_guid}'
            )
            grouped_chunks.setdefault((source_type, item_key), []).append(chunk)
    else:
        grouped_chunks[(None, None)] = chunks

    completed = 0
    total = len(chunks)
    for (source_type, item_key), item_chunks in grouped_chunks.items():
        for i in range(0, len(item_chunks), EMBED_BATCH_SIZE):
            batch_chunks = item_chunks[i : i + EMBED_BATCH_SIZE]
            response = openai_client.embeddings.create(
                input=[chunk['content'] for chunk in batch_chunks],
                model=config.openai.embedding_model,
            )
            for chunk, result in zip(batch_chunks, response.data):
                chunk['embedding'] = result.embedding

            if on_usage:
                total_tokens = getattr(getattr(response, 'usage', None), 'total_tokens', None)
                if total_tokens is None:
                    raise RuntimeError("Embedding response did not include total_tokens")
                on_usage(source_type, item_key, total_tokens)

            completed += len(batch_chunks)
            if on_progress:
                on_progress(completed, total)

    return chunks


def push_to_index(search_client: SearchClient, chunks: List[dict], on_progress=None) -> int:
    """
    Pushes all chunks to Azure AI Search in batches.
    Returns the total number of successfully indexed documents.

    *on_progress(done, total)* is called after each batch if provided.
    """
    succeeded = 0
    for i in range(0, len(chunks), PUSH_BATCH_SIZE):
        batch = chunks[i : i + PUSH_BATCH_SIZE]
        results = search_client.upload_documents(documents=batch)
        succeeded += sum(1 for r in results if r.succeeded)
        if on_progress:
            on_progress(min(i + PUSH_BATCH_SIZE, len(chunks)), len(chunks))
    return succeeded


def extract_and_chunk_file(
    tmp_path: str,
    now_application_guid: Optional[str],
    doc_meta: dict,
    return_usage: bool = False,
) -> tuple[List[dict], List[dict]] | tuple[List[dict], List[dict], dict]:
    """
    Runs Document Intelligence on *tmp_path*, then builds text and artifact chunks.
    Returns chunk dicts ready for embedding and extracted artifact payloads.
    """
    logger.info(
        "Processing document '%s' for NoW application %s",
        doc_meta.get('document_name', ''),
        now_application_guid,
    )

    pipeline = create_document_indexing_pipeline()

    result = pipeline.run(
        {
            'metadata_builder': {
                'now_application_guid': now_application_guid,
                'doc_meta': doc_meta,
            },
            'analyzer': {
                'tmp_path': tmp_path,
            },
            'artifact_extractor': {
                'doc_meta': doc_meta,
                'tmp_path': tmp_path,
            },
        },
        include_outputs_from={'analyzer'},
    )

    chunks = result['chunk_merger']['chunks']
    artifacts = result['chunk_merger']['artifacts']
    if return_usage:
        return chunks, artifacts, {'di_pages': result['analyzer']['page_count']}
    return chunks, artifacts
