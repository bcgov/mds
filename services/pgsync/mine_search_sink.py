"""PGSync entrypoint that tees record indexes to a Celery queue.

Documents are written to Elasticsearch as usual and then queued so the permits
worker can embed them into Azure AI Search.
"""
import json
import logging
import os

import redis
from celery import Celery
from pgsync import sync as pgsync_sync
from pgsync.search_client import SearchClient

logger = logging.getLogger(__name__)

REDIS_URL = "redis://:{}@{}:{}/{}".format(
    os.environ.get("CELERY_REDIS_PASS", os.environ.get("REDIS_AUTH", "")),
    os.environ.get("CELERY_REDIS_HOST", os.environ.get("REDIS_HOST", "redis")),
    os.environ.get("CELERY_REDIS_PORT", os.environ.get("REDIS_PORT", "6379")),
    os.environ.get("CELERY_REDIS_DB", "0"),
)
QUEUE = os.environ.get("MINE_SEARCH_QUEUE", "permits")
PENDING_KEY = "mine_search_record_pending:{}:{}"
PENDING_TTL_SECONDS = 24 * 3600


class TeeSearchClient(SearchClient):
    """Writes to Elasticsearch first, then queues the same documents."""

    def __init__(self):
        super().__init__()
        self._redis = redis.Redis.from_url(REDIS_URL, decode_responses=True)
        self._celery = Celery(broker=REDIS_URL)

    def bulk(self, index, actions, **kwargs):
        actions = list(actions)
        super().bulk(index, actions, **kwargs)
        # Only the latest document per id matters; the worker diffs it against Azure.
        latest = {}
        for action in actions:
            doc_id = action.get("_id")
            if doc_id is None:
                continue
            deleted = action.get("_op_type") == "delete"
            latest[str(doc_id)] = (deleted, action.get("_source"))
        for doc_id, (deleted, source) in latest.items():
            if not deleted:
                self._redis.set(
                    PENDING_KEY.format(index, doc_id),
                    json.dumps(source, default=str),
                    ex=PENDING_TTL_SECONDS,
                )
            self._celery.send_task(
                "mine_search.sync_record_document",
                args=[index, doc_id, deleted],
                queue=QUEUE,
            )


_original_init = pgsync_sync.Sync.__init__
_original_make_search_client = pgsync_sync.Sync.make_search_client


def _init(self, doc, *args, **kwargs):
    # Indexes opt in with "mine_search": true in schema.json.
    self._mine_search = bool(doc.get("mine_search"))
    _original_init(self, doc, *args, **kwargs)


def _make_search_client(self):
    if getattr(self, "_mine_search", False):
        return TeeSearchClient()
    return _original_make_search_client(self)


pgsync_sync.Sync.__init__ = _init
pgsync_sync.Sync.make_search_client = _make_search_client


if __name__ == "__main__":
    import runpy
    import shutil
    import sys

    # Run the stock console script in-process so it picks up the patched Sync class.
    script = shutil.which(sys.argv[1])
    sys.argv = sys.argv[1:]
    runpy.run_path(script, run_name="__main__")
