import uuid

from werkzeug.exceptions import Conflict

from app.api.mines.mine.models.mine import Mine
from app.api.mines.search.mine_search_service import MineSearchService


def index_mines(
    mine_guids: list[str] | None = None,
    source_types: list[str] | None = None,
    mode: str = "changed",
    include_all: bool = False,
) -> tuple[int, int]:
    if mode not in {"changed", "full"}:
        raise ValueError("mode must be either 'changed' or 'full'.")
    if not mine_guids and not include_all:
        raise ValueError("Specify at least one --mine-guid or pass --all.")

    query = Mine.query.filter_by(deleted_ind=False).order_by(Mine.mine_guid)
    if mine_guids:
        try:
            normalized_guids = {str(uuid.UUID(mine_guid)) for mine_guid in mine_guids}
        except ValueError as exc:
            raise ValueError(f"Invalid mine GUID: {exc}") from exc
        mines = query.filter(Mine.mine_guid.in_(normalized_guids)).all()
        found_guids = {str(mine.mine_guid) for mine in mines}
        missing_guids = normalized_guids - found_guids
        if missing_guids:
            raise ValueError(f"Unknown mine GUID(s): {', '.join(sorted(missing_guids))}")
    else:
        mines = query.all()

    queued = 0
    skipped = 0
    service = MineSearchService()
    for mine in mines:
        try:
            result = service.start_indexing(
                str(mine.mine_guid),
                source_types=source_types,
                mode=mode,
                trigger_type="scheduled",
            )
        except Conflict as exc:
            skipped += 1
            print(f"Skipped mine {mine.mine_guid}: {exc.description}")
            continue
        print(f"Queued mine {mine.mine_guid} run {result['run_id']}")
        queued += 1

    return queued, skipped
