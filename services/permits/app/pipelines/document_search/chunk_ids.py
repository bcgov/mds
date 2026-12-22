import hashlib


def make_chunk_id(
    scope_guid: str,
    source_type: str,
    item_guid: str,
    chunk_index: str,
) -> str:
    key = f"{scope_guid}:{source_type}:{item_guid}:{chunk_index}"
    return hashlib.sha256(key.encode()).hexdigest()
