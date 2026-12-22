from app.api.mines.search.bulk_service import (
    BulkLimitExceeded,
    MineSearchBulkService,
)
from app.api.utils.access_decorators import requires_role_view_all
from app.api.utils.feature_flag import Feature, is_feature_enabled
from app.api.utils.resources_mixins import UserMixin
from app.extensions import api
from flask import request
from flask_restx import Resource
from werkzeug.exceptions import BadRequest, Forbidden, UnprocessableEntity


def _require_mine_search_feature():
    if not is_feature_enabled(Feature.MINE_SEARCH):
        raise Forbidden("Mine search is not enabled.")


def _page_parameter(name: str, default: int) -> int:
    value = request.args.get(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise BadRequest(f"{name} must be an integer.") from exc


def _optional_boolean_parameter(name: str):
    value = request.args.get(name)
    if value is None:
        return None
    normalized = value.strip().lower()
    if normalized in {"true", "1"}:
        return True
    if normalized in {"false", "0"}:
        return False
    raise BadRequest(f"{name} must be true or false.")


class MineSearchBulkResource(Resource, UserMixin):
    @requires_role_view_all
    def post(self):
        _require_mine_search_feature()
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            raise BadRequest("Request body must be a JSON object.")

        mine_guids = body.get("mine_guids")
        filters = body.get("filters")
        source_types = body.get("source_types")
        mode = body.get("mode", "changed")
        dry_run = body.get("dry_run")
        if filters is not None and not isinstance(filters, dict):
            raise BadRequest("filters must be a JSON object.")
        if mine_guids is not None and not isinstance(mine_guids, list):
            raise BadRequest("mine_guids must be an array.")
        if source_types is not None and not isinstance(source_types, list):
            raise BadRequest("source_types must be an array.")
        if source_types is not None and not all(
            isinstance(source_type, str) for source_type in source_types
        ):
            raise BadRequest("source_types must contain only strings.")
        if not isinstance(dry_run, bool):
            raise BadRequest("dry_run must be a boolean.")

        try:
            if dry_run:
                return MineSearchBulkService.dry_run(
                    mine_guids,
                    filters,
                    source_types,
                    mode,
                ), 200
            return MineSearchBulkService.start_bulk(
                mine_guids,
                filters,
                source_types,
                mode,
            ), 202
        except BulkLimitExceeded as exc:
            raise UnprocessableEntity(str(exc)) from exc
        except ValueError as exc:
            raise BadRequest(str(exc)) from exc


class MineSearchRunsResource(Resource, UserMixin):
    @requires_role_view_all
    def get(self):
        _require_mine_search_feature()
        try:
            return MineSearchBulkService.get_runs(
                request.args.get("bulk_batch_id"),
                request.args.get("status"),
                _page_parameter("page", 1),
                _page_parameter("per_page", 25),
                request.args.get("mine_guid"),
            ), 200
        except ValueError as exc:
            raise BadRequest(str(exc)) from exc


class MineSearchIndexRunResource(Resource, UserMixin):
    @requires_role_view_all
    def get(self, run_id):
        _require_mine_search_feature()
        try:
            return MineSearchBulkService.get_run(run_id), 200
        except ValueError as exc:
            raise BadRequest(str(exc)) from exc

    @requires_role_view_all
    def delete(self, run_id):
        _require_mine_search_feature()
        try:
            return MineSearchBulkService.cancel_run(run_id), 200
        except ValueError as exc:
            raise BadRequest(str(exc)) from exc


class MineSearchRetryIndexRunResource(Resource, UserMixin):
    @requires_role_view_all
    def post(self, run_id):
        _require_mine_search_feature()
        try:
            return MineSearchBulkService.retry_run(run_id), 202
        except ValueError as exc:
            raise BadRequest(str(exc)) from exc


class MineSearchMinePickerResource(Resource, UserMixin):
    @requires_role_view_all
    def get(self):
        _require_mine_search_feature()
        try:
            return MineSearchBulkService.get_mine_picker(
                request.args.get("q"),
                request.args.get("region"),
                _optional_boolean_parameter("major_mine_ind"),
                _optional_boolean_parameter("has_permits"),
                _page_parameter("page", 1),
                _page_parameter("per_page", 25),
                request.args.get("mine_guid"),
            ), 200
        except ValueError as exc:
            raise BadRequest(str(exc)) from exc
