"""Turns PGSync documents into searchable mine records using per-index templates.

Each file in `templates/` maps one PGSync index (see services/pgsync/schema.json) to
the records indexed from it. Template strings are sandboxed Jinja; `doc` is the PGSync
document and `item` is the current element when a record uses `for_each`.
"""
import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import yaml
from jinja2 import ChainableUndefined, Template, TemplateError
from jinja2.sandbox import SandboxedEnvironment

from app.pipelines.mine_search import template_helpers as helpers

TEMPLATE_DIR = Path(__file__).parent / "templates"
_RECORD_KEYS = {
    "source_type",
    "type_label",
    "for_each",
    "vars",
    "mine_guid",
    "id",
    "guid",
    "source_label",
    "deleted",
    "breadcrumb",
    "fields",
}
_REQUIRED_KEYS = {"source_type", "type_label", "mine_guid", "id"}


class RecordTemplateError(ValueError):
    pass


@dataclass(frozen=True)
class RecordSpec:
    source_type: str
    type_label: str
    mine_guid: Template
    id: Template
    guid: Template | None = None
    source_label: Template | None = None
    for_each: Callable | None = None
    deleted: Callable | None = None
    vars: tuple = ()
    breadcrumb: tuple = ()
    fields: tuple = ()


@dataclass(frozen=True)
class IndexTemplate:
    index: str
    records: tuple[RecordSpec, ...] = field(default_factory=tuple)


@lru_cache(maxsize=1)
def _environment() -> SandboxedEnvironment:
    env = SandboxedEnvironment(
        undefined=ChainableUndefined, finalize=helpers.format_value, autoescape=False
    )
    env.filters.update(helpers.FILTERS)
    env.globals.update(helpers.GLOBALS)
    return env


def _pairs(entries, where: str) -> list[tuple[str, str]]:
    """Reads `- Label: template` entries, which keep their order in YAML."""
    pairs = []
    for entry in entries or []:
        if not isinstance(entry, dict) or len(entry) != 1:
            raise RecordTemplateError(f"{where}: each entry must be a single 'Label: template' pair.")
        (label, template), = entry.items()
        pairs.append((str(label), str(template)))
    return pairs


def _parse_record(raw: dict, where: str) -> RecordSpec:
    if not isinstance(raw, dict):
        raise RecordTemplateError(f"{where}: a record must be a mapping.")
    unknown = set(raw) - _RECORD_KEYS
    if unknown:
        raise RecordTemplateError(f"{where}: unknown keys {sorted(unknown)}.")
    missing = _REQUIRED_KEYS - set(raw)
    if missing:
        raise RecordTemplateError(f"{where}: missing keys {sorted(missing)}.")
    env = _environment()
    where = f"{where} ({raw['source_type']})"

    def text(key):
        return env.from_string(str(raw[key])) if raw.get(key) is not None else None

    def expression(key):
        return env.compile_expression(str(raw[key])) if raw.get(key) is not None else None

    try:
        variables = tuple(
            (name, env.compile_expression(expr)) for name, expr in _pairs(raw.get("vars"), where)
        )
        return RecordSpec(
            source_type=raw["source_type"],
            type_label=raw["type_label"],
            mine_guid=text("mine_guid"),
            id=text("id"),
            guid=text("guid"),
            source_label=text("source_label"),
            for_each=expression("for_each"),
            deleted=expression("deleted"),
            vars=variables,
            breadcrumb=tuple((label, env.from_string(t)) for label, t in _pairs(raw.get("breadcrumb"), where)),
            fields=tuple((label, env.from_string(t)) for label, t in _pairs(raw.get("fields"), where)),
        )
    except TemplateError as exc:
        raise RecordTemplateError(f"{where}: {exc}") from exc


@lru_cache(maxsize=1)
def load_templates() -> dict[str, IndexTemplate]:
    templates = {}
    for path in sorted(TEMPLATE_DIR.glob("*.yaml")):
        raw = yaml.safe_load(path.read_text()) or {}
        index = raw.get("index")
        if not index or not isinstance(raw.get("records"), list):
            raise RecordTemplateError(f"{path.name}: needs 'index' and a 'records' list.")
        if index in templates:
            raise RecordTemplateError(f"{path.name}: duplicate template for index {index}.")
        templates[index] = IndexTemplate(
            index, tuple(_parse_record(r, path.name) for r in raw["records"])
        )
    return templates


def record_indexes() -> tuple[str, ...]:
    return tuple(load_templates())


def source_types() -> tuple[str, ...]:
    return tuple(
        dict.fromkeys(r.source_type for t in load_templates().values() for r in t.records)
    )


def _render(spec: RecordSpec, ctx: dict, as_of: str) -> dict | None:
    mine_guid = spec.mine_guid.render(**ctx).strip()
    if not mine_guid:
        return None
    record_id = spec.id.render(**ctx).strip()
    if not record_id:
        raise ValueError(f"{spec.source_type} record is missing its record identifier.")
    guid = (spec.guid.render(**ctx).strip() if spec.guid else "") or record_id
    label = (spec.source_label.render(**ctx).strip() if spec.source_label else "") or guid
    deleted = bool(spec.deleted(**ctx)) if spec.deleted else False

    lines = []
    for name, template in (*spec.breadcrumb, *spec.fields):
        value = template.render(**ctx).strip()
        if value:
            lines.append(f"{name}: {value}")
    text = "" if deleted else "\n".join([spec.type_label, *lines])
    digest = hashlib.sha256(
        json.dumps(
            [mine_guid, spec.source_type, record_id, guid, label, text],
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    return {
        "mine_guid": mine_guid,
        "source_type": spec.source_type,
        "record_id": record_id,
        "source_guid": guid,
        "source_label": label,
        "as_of": as_of,
        "content_hash": digest,
        "text": text,
        "deleted": deleted,
    }


def build_records(index: str, doc, observed_at: datetime | None = None) -> list[dict]:
    """Renders every record a PGSync document of `index` yields."""
    template = load_templates().get(index)
    if template is None:
        raise ValueError(f"Unsupported record index: {index}")
    as_of = (observed_at or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()

    records: dict[tuple, dict] = {}
    for spec in template.records:
        items = spec.for_each(doc=doc) if spec.for_each else [doc]
        for item in helpers.as_list(items) if spec.for_each else items:
            ctx = {"doc": doc, "item": item}
            for name, expression in spec.vars:
                ctx[name] = expression(**ctx)
            record = _render(spec, ctx, as_of)
            if record is None:
                continue
            key = (record["mine_guid"], record["source_type"], record["record_id"])
            existing = records.get(key)
            if existing and existing["content_hash"] != record["content_hash"]:
                raise ValueError(f"Duplicate record key: {record['source_type']}:{record['record_id']}")
            records[key] = record
    return list(records.values())
