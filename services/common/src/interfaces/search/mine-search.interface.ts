export interface MineSearchDocument {
  id: string;
  content: string;
  meta: {
    mine_guid: string;
    source_type?: string;
    source_guid?: string;
    source_label?: string;
    record_id?: string;
    document_manager_guid?: string;
    artifact_document_manager_guid?: string;
    artifact_presigned_url?: string;
    artifact_page_number?: number;
    source_number?: number;
    [key: string]: unknown;
  };
  score: number | null;
}

export interface MineSearchCitation {
  n: number;
  mine_guid: string;
  source_type?: string;
  source_guid?: string;
  source_label?: string;
  record_id?: string;
  document_manager_guid?: string;
  artifact_page_number?: number;
}

export interface MineSearchAnswer {
  answer_markdown: string;
  source_counts: Record<string, number>;
  citations: MineSearchCitation[];
  usage?: Array<{
    meter: string;
    model: string;
    quantity: number;
  }>;
}

export interface MineSearchResult {
  documents: MineSearchDocument[];
  prompt: MineSearchAnswer | null;
  facets?: {
    source_type: Array<{ value: string; count: number }>;
  };
}

export interface MineIndexSource {
  source_type: string;
  label: string;
  kind: "document" | "record";
  count: number;
  last_indexed: string | null;
  records_as_of: string | null;
  status: string;
}
