import hashlib
import time
from uuid import UUID

from app.api.mines.mine.models.mine import Mine
from app.api.mines.search.mine_search_service import MineSearchService
from app.api.utils.access_decorators import requires_role_view_all
from app.api.utils.feature_flag import Feature, is_feature_enabled
from app.api.utils.resources_mixins import UserMixin
from app.config import Config
from app.extensions import api, cache
from flask import Response, current_app, request, stream_with_context
from flask_restx import Resource, fields
from werkzeug.exceptions import BadRequest, Forbidden, NotFound, TooManyRequests

MINE_SEARCH_QUERY_MODEL = api.model(
    "MineSearchQuery",
    {"query": fields.String(required=True)},
)
MINE_SEARCH_INDEX_MODEL = api.model(
    "MineSearchIndex",
    {
        "source_types": fields.List(fields.String, required=False),
        "mode": fields.String(required=False, default="changed"),
        "now_application_guid": fields.String(required=False),
    },
)


def _mine_for_search(mine_guid):
    if not is_feature_enabled(Feature.MINE_SEARCH):
        raise Forbidden("Mine search is not enabled.")
    mine = Mine.find_by_mine_guid(mine_guid)
    if not mine:
        raise NotFound("Mine not found.")
    return mine


def _increment_request_counter(key: str) -> int:
    backend = cache.cache
    client = getattr(backend, "_write_client", None)
    if client is not None:
        # Flask-Caching pickles values, which Redis INCR cannot increment, so use a raw counter.
        raw_key = f"{backend.key_prefix}{key}"
        pipe = client.pipeline()
        pipe.incr(raw_key)
        pipe.expire(raw_key, 61)
        return int(pipe.execute()[0])
    if backend.add(key, 1, timeout=61):
        return 1
    count = (backend.get(key) or 0) + 1
    backend.set(key, count, timeout=61)
    return count


def _enforce_search_rate_limit(user_id: str, mine_guid: str):
    limit = Config.MINE_SEARCH_REQUESTS_PER_MINUTE
    if limit < 1:
        raise RuntimeError("MINE_SEARCH_REQUESTS_PER_MINUTE must be at least 1.")

    user_key = hashlib.sha256(user_id.encode("utf-8")).hexdigest()
    minute = int(time.time() // 60)
    key = f"mine_search:request_limit:{user_key}:{minute}"
    request_count = _increment_request_counter(key)

    if request_count > limit:
        current_app.logger.warning(
            "Mine-search request limit exceeded",
            extra={
                "event": "mine_search.rate_limited",
                "mine_guid": mine_guid,
                "request_count": request_count,
                "request_limit": limit,
            },
        )
        raise TooManyRequests("Search rate limit exceeded. Try again in a minute.")


class MineSearchResource(Resource, UserMixin):
    @requires_role_view_all
    @api.expect(MINE_SEARCH_QUERY_MODEL, validate=True)
    def post(self, mine_guid):
        mine = _mine_for_search(mine_guid)

        request_data = request.get_json()
        query = request_data.get("query") if isinstance(request_data, dict) else None
        if isinstance(query, str):
            query = query.strip()
        if not isinstance(query, str) or not query or len(query) > 500:
            raise BadRequest("query must contain between 1 and 500 characters.")

        _enforce_search_rate_limit(self.get_user_info(), str(mine.mine_guid))
        stream = MineSearchService().search(
            str(mine.mine_guid),
            {"query": query},
        )
        return Response(
            stream_with_context(stream),
            mimetype="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
                "Connection": "keep-alive",
            },
        )


class MineSearchSourcesResource(Resource, UserMixin):
    @requires_role_view_all
    def get(self, mine_guid):
        mine = _mine_for_search(mine_guid)
        return MineSearchService().get_sources(str(mine.mine_guid)), 200


class MineSearchIndexResource(Resource, UserMixin):
    @requires_role_view_all
    @api.expect(MINE_SEARCH_INDEX_MODEL, validate=True)
    def post(self, mine_guid):
        mine = _mine_for_search(mine_guid)
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            raise BadRequest("Request body must be a JSON object.")

        source_types = body.get("source_types")
        if source_types is not None and (
            not isinstance(source_types, list)
            or not source_types
            or not all(isinstance(source_type, str) for source_type in source_types)
        ):
            raise BadRequest("source_types must be a non-empty array of strings.")

        mode = body.get("mode", "changed")
        if mode not in {"changed", "full"}:
            raise BadRequest("mode must be either 'changed' or 'full'.")

        now_application_guid = body.get("now_application_guid")
        if now_application_guid is not None:
            try:
                now_application_guid = str(UUID(str(now_application_guid)))
            except ValueError as exc:
                raise BadRequest("now_application_guid must be a valid UUID.") from exc

        try:
            result = MineSearchService().start_indexing(
                str(mine.mine_guid),
                source_types=source_types,
                mode=mode,
                now_application_guid=now_application_guid,
            )
        except ValueError as exc:
            raise BadRequest(str(exc)) from exc
        return result, 202

    @requires_role_view_all
    def delete(self, mine_guid):
        mine = _mine_for_search(mine_guid)
        return MineSearchService().cancel_indexing(str(mine.mine_guid)), 200


class MineSearchIndexStatusResource(Resource, UserMixin):
    @requires_role_view_all
    def get(self, mine_guid):
        mine = _mine_for_search(mine_guid)
        now_application_guid = request.args.get("now_application_guid")
        if now_application_guid:
            try:
                now_application_guid = str(UUID(now_application_guid))
            except ValueError as exc:
                raise BadRequest("now_application_guid must be a valid UUID.") from exc
        return (
            MineSearchService().get_index_status(
                str(mine.mine_guid), now_application_guid or None
            ),
            200,
        )
