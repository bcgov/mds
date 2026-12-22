from functools import lru_cache
from typing import Mapping

from app.pipelines.document_search.chunk_ids import make_chunk_id

RECORD_CHUNK_MAX_TOKENS = 6000


def record_hash_key(mine_guid: str, source_type: str, record_id: str) -> str:
    return f"mine_search_record_hash:{mine_guid}:{source_type}:{record_id}"


def record_task_key(mine_guid: str, source_type: str, record_id: str) -> str:
    return f"mine_doc_index:mine:{mine_guid}:record:{source_type}:{record_id}"


@lru_cache(maxsize=1)
def _record_encoding():
    import tiktoken

    return tiktoken.get_encoding("cl100k_base")


def split_record_text(text: str, max_tokens: int = RECORD_CHUNK_MAX_TOKENS) -> list[str]:
    if max_tokens < 1:
        raise ValueError("max_tokens must be at least one.")
    if not text or not text.strip():
        return []
    encoding = _record_encoding()
    tokens = encoding.encode(text, disallowed_special=())
    return [
        encoding.decode(tokens[start : start + max_tokens])
        for start in range(0, len(tokens), max_tokens)
    ]


def build_record_chunks(item: Mapping) -> list[dict]:
    mine_guid = str(item["mine_guid"])
    source_type = str(item["source_type"])
    record_id = str(item["record_id"])
    source_guid = str(item.get("source_guid") or record_id)
    source_label = str(item.get("source_label") or source_type)
    text = item.get("text") or ""

    chunks = []
    for chunk_index, content in enumerate(split_record_text(text)):
        chunks.append(
            {
                "id": make_chunk_id(
                    mine_guid,
                    source_type,
                    record_id,
                    str(chunk_index),
                ),
                "content": content,
                "now_application_guid": None,
                "mine_guid": mine_guid,
                "source_type": source_type,
                "source_guid": source_guid,
                "source_label": source_label,
                "record_id": record_id,
                "as_of": item.get("as_of") or None,
                "content_hash": item.get("content_hash"),
                "document_manager_guid": None,
                "document_name": source_label,
                "document_type": "record",
                "submitted_date": None,
                "artifact_type": "record",
                "artifact_id": None,
                "artifact_page_number": None,
                "artifact_bounding_box_left": None,
                "artifact_bounding_box_top": None,
                "artifact_bounding_box_right": None,
                "artifact_bounding_box_bottom": None,
            }
        )
    return chunks
