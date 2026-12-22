export interface RecordField {
  label: string;
  value: string;
}

export interface ParsedRecord {
  title: string;
  mine?: string;
  permit?: string;
  fields: RecordField[];
}

const FIELD_LINE = /^([A-Z][A-Za-z' ]{0,40}):\s*(.*)$/;
const ISO_DATE = /\b(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?/g;
const HIDDEN_LABELS = new Set(["display order", "related permit id", "category code"]);
const BREADCRUMB_LABELS = new Set(["mine", "permit"]);

export const LONG_TEXT_LABELS = new Set([
  "description",
  "condition",
  "note",
  "work plan",
  "preamble",
  "land description",
  "location",
  "addresses",
  "mine types",
  "work periods",
]);

const PRIORITY_FIELDS: Record<string, string[]> = {
  report_submission: ["report", "status", "submission date", "due date", "submitter"],
  required_report: ["report", "due date", "received date", "submitter", "description"],
  mine_summary: ["status", "region", "mine types", "location", "note"],
  permit: ["permit status", "permittee", "tenure", "commodity", "active security", "remaining outstanding liability"],
  permit_amendment: ["issue date", "authorization end date", "status", "type", "description"],
  permit_condition: ["category", "status", "condition path", "condition"],
  party_appointment: ["party", "appointment type code", "start date", "end date", "status"],
  party: ["name", "email", "phone", "addresses"],
  explosives_permit: [
    "permit number",
    "application status",
    "issue date",
    "expiry date",
    "description",
  ],
  notice_of_departure: ["notice number", "title", "status", "type", "description"],
  now_application: ["notice of work number", "property", "submitted date", "work plan"],
};

const DEFAULT_VISIBLE_FIELDS = 5;

export const formatDateTime = (year: string, month: string, day: string) => {
  const date = new Date(Number(year), Number(month) - 1, Number(day));
  if (Number.isNaN(date.getTime())) return undefined;
  return date.toLocaleDateString("en-CA", {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
};

const cleanValue = (raw: string): string => {
  let value = raw.trim();
  if (value.includes(";")) {
    const segments = value
      .split(/;\s*/)
      .filter((segment) => !/^[A-Za-z ]+ (Ind|Code):/i.test(segment.trim()));
    value = segments.join("; ");
  }
  value = value.replace(ISO_DATE, (_match, year, month, day) => {
    return formatDateTime(year, month, day) ?? _match;
  });
  return value;
};

export const parseRecordContent = (content: string): ParsedRecord | null => {
  if (!content || !content.includes("\n")) return null;
  const lines = content.split("\n");
  const parsed: ParsedRecord = { title: "", fields: [] };
  lines.forEach((line, index) => {
    const match = FIELD_LINE.exec(line);
    if (!match) {
      if (index === 0) {
        parsed.title = line.trim();
      } else if (parsed.fields.length && line.trim()) {
        parsed.fields[parsed.fields.length - 1].value += `\n${line.trim()}`;
      }
      return;
    }
    const label = match[1].trim();
    const key = label.toLowerCase();
    const value = cleanValue(match[2]);
    if (!value || HIDDEN_LABELS.has(key) || /\bInd$/i.test(label)) return;
    if (key === "mine") {
      parsed.mine = value;
    } else if (key === "permit") {
      parsed.permit = value;
    } else if (!BREADCRUMB_LABELS.has(key)) {
      parsed.fields.push({ label, value });
    }
  });
  return parsed.fields.length ? parsed : null;
};

export const splitFields = (sourceType: string, fields: RecordField[]) => {
  const priority = PRIORITY_FIELDS[sourceType];
  const isPrimary = (field: RecordField, index: number) =>
    priority
      ? priority.includes(field.label.toLowerCase())
      : index < DEFAULT_VISIBLE_FIELDS;
  const primary = fields.filter(isPrimary);
  const rest = fields.filter((field, index) => !isPrimary(field, index));
  return primary.length ? { primary, rest } : { primary: fields.slice(0, DEFAULT_VISIBLE_FIELDS), rest: fields.slice(DEFAULT_VISIBLE_FIELDS) };
};

export const searchTerms = (query?: string): string[] =>
  Array.from(
    new Set(
      (query ?? "")
        .toLowerCase()
        .split(/\s+/)
        .map((term) => term.replace(/[^\p{L}\p{N}-]/gu, ""))
        .filter((term) => term.length > 2)
    )
  );

export const sourceTypeLabel = (sourceType?: string) => {
  const label = (sourceType || "record").replace(/[_\s-]+/g, " ").trim();
  return label.charAt(0).toUpperCase() + label.slice(1);
};
