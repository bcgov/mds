"""Filters and helpers available to mine-search record templates."""
import json
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation

from jinja2 import Undefined

_INTERNAL_KEYS = {"deleted_ind", "mine_guid"}


def format_value(value) -> str:
    """Renders any value as search text; applied to every `{{ }}` output in a template."""
    if value is None or isinstance(value, Undefined):
        return ""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, Mapping):
        description = value.get("description")
        if description:
            return format_value(description)
        parts = []
        for key in sorted(value):
            if key in _INTERNAL_KEYS or key.endswith(("_guid", "_id")):
                continue
            formatted = format_value(value[key])
            if formatted:
                parts.append(f"{key.replace('_', ' ').title()}: {formatted}")
        return "; ".join(parts)
    if isinstance(value, list):
        ordered = sorted(
            value, key=lambda entry: json.dumps(entry, sort_keys=True, default=str)
        )
        return "; ".join(
            formatted for entry in ordered if (formatted := format_value(entry))
        )
    return str(value).strip()


def as_list(value) -> list[dict]:
    """Normalises a PGSync relationship (object or list) to a list of objects."""
    if isinstance(value, Mapping):
        return [dict(value)]
    if isinstance(value, list):
        return [item for item in value if isinstance(item, Mapping)]
    return []


def mine_label(mine) -> str:
    mine = mine if isinstance(mine, Mapping) else {}
    return " - ".join(
        str(value).strip() for value in (mine.get("mine_name"), mine.get("mine_no")) if value
    )


def money(value) -> str:
    try:
        return f"${Decimal(str(value)):,.2f}" if value not in (None, "") else ""
    except InvalidOperation:
        return ""


def permittee(appointments) -> str:
    current = [
        a
        for a in as_list(appointments)
        if a.get("mine_party_appt_type_code") == "PMT" and not a.get("deleted_ind")
    ]
    current.sort(key=lambda a: str(a.get("start_date") or ""), reverse=True)
    for appointment in current:
        party = as_list(appointment.get("party"))
        if party:
            name = " ".join(
                str(v) for v in (party[0].get("first_name"), party[0].get("party_name")) if v
            )
            if name:
                return name
    return ""


def site_property(site_properties, kind: str) -> str:
    """Distinct active tenure, disturbance or commodity descriptions of a permit."""
    found = set()
    for entry in as_list(site_properties):
        if entry.get("active_ind") is False:
            continue
        if kind == "tenure":
            found.add(_description(entry.get("tenure")))
            continue
        for detail in as_list(entry.get("details")):
            if detail.get("active_ind") is not False:
                found.add(_description(detail.get(kind)))
    return "; ".join(sorted(text for text in found if text))


def active_security(bonds) -> str:
    amounts = []
    for bond in as_list(bonds):
        if bond.get("bond_status_code") != "ACT":
            continue
        try:
            amounts.append(Decimal(str(bond.get("amount"))))
        except InvalidOperation:
            continue
    return f"${sum(amounts):,.2f}" if amounts else ""


def appointed_mines(appointments) -> list[dict]:
    """Distinct mines referenced by a party's appointments."""
    mines: dict[str, dict] = {}
    for appointment in as_list(appointments):
        for mine in as_list(appointment.get("mine")):
            if mine.get("mine_guid"):
                mines[str(mine["mine_guid"])] = {
                    key: mine[key] for key in ("mine_guid", "mine_name", "mine_no") if key in mine
                }
        guid = appointment.get("mine_guid")
        if guid and str(guid) not in mines:
            mines[str(guid)] = {"mine_guid": guid}
    return list(mines.values())


def _description(value) -> str:
    return str(value.get("description") or "") if isinstance(value, Mapping) else ""


_ROMAN_NUMERALS = (
    (1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"),
    (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i"),
)


def _number_to_letter(number: int) -> str:
    result = ""
    while number > 0:
        number, remainder = divmod(number - 1, 26)
        result = chr(97 + remainder) + result
    return result


def _number_to_roman(number: int) -> str:
    result = ""
    for value, numeral in _ROMAN_NUMERALS:
        while number >= value:
            result += numeral
            number -= value
    return result


def _parent_chain(condition: Mapping, conditions_by_id: Mapping[str, dict]) -> list[dict]:
    chain = []
    seen = {str(condition.get("permit_condition_id"))}
    parent_id = condition.get("parent_permit_condition_id")
    while parent_id is not None:
        parent_key = str(parent_id)
        if parent_key in seen:
            raise ValueError("Permit condition hierarchy contains a cycle.")
        parent = conditions_by_id.get(parent_key)
        if parent is None:
            raise ValueError(f"Permit condition parent {parent_key} is missing from its tree.")
        chain.append(parent)
        seen.add(parent_key)
        parent_id = parent.get("parent_permit_condition_id")
    return chain


def _step(condition: Mapping, depth: int) -> str:
    raw_step = condition.get("step")
    if raw_step is not None:
        return str(raw_step)
    display_order = condition.get("display_order")
    if display_order is None:
        raise ValueError("Permit condition is missing display_order.")
    display_order = int(display_order)
    step_format = depth % 3
    if step_format == 0:
        return f"{display_order}."
    if step_format == 1:
        return f"{_number_to_letter(display_order)}."
    return f"{_number_to_roman(display_order)}."


def _category(condition: Mapping) -> str:
    return _description(condition.get("category")) or str(
        condition.get("condition_category_code") or ""
    )


def _step_path(condition: Mapping, parents: list[dict]) -> str:
    steps = [
        _step(parent, len(_parent_chain(parent, {str(c.get("permit_condition_id")): c for c in parents})))
        for parent in reversed(parents)
    ]
    steps.append(_step(condition, len(parents)))
    steps = [step for step in steps if step]
    return ".".join([_category(condition)] + steps) if steps else ""


def condition_view(condition, conditions) -> dict:
    """Resolves a permit condition's path, category and text within its condition tree.

    A step-less child of a stepped parent is merged into the parent's text and path.
    `deleted` is true when the condition or any ancestor is deleted.
    """
    condition = dict(condition)
    conditions_by_id = {
        str(c["permit_condition_id"]): dict(c)
        for c in as_list(conditions)
        if c.get("permit_condition_id") is not None
    }
    condition_id = condition.get("permit_condition_id")
    if condition_id is None:
        raise ValueError("Permit condition is missing permit_condition_id.")
    conditions_by_id[str(condition_id)] = condition

    parents = _parent_chain(condition, conditions_by_id)
    parent = parents[0] if parents else None
    text = str(condition.get("condition") or "").strip()
    category = _category(condition)
    path = _step_path(condition, parents)
    display_order = condition.get("display_order")

    if condition.get("step") == "" and parent is not None and bool(parent.get("step")):
        parent_text = str(parent.get("condition") or "").strip()
        text = "\n".join(part for part in (parent_text, text) if part)
        path = _step_path(parent, parents[1:])
        category = _category(parent)
        display_order = parent.get("display_order")

    return {
        "text": text,
        "category": category,
        "path": path,
        "display_order": display_order,
        "status": _description(condition.get("status"))
        or str(condition.get("permit_condition_status_code") or ""),
        "deleted": any(c.get("deleted_ind") for c in [condition, *parents]),
    }


FILTERS = {
    "active_security": active_security,
    "appointed_mines": appointed_mines,
    "as_list": as_list,
    "mine_label": mine_label,
    "money": money,
    "permittee": permittee,
    "site_property": site_property,
}
GLOBALS = {"condition_view": condition_view}
