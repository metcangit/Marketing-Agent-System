export type JsonValue = string | number | boolean | null | JsonValue[] | { [key: string]: JsonValue };

export interface ClientSummary {
  id: number;
  name: string;
}

export interface AuditRun {
  id: number;
  website_id: number;
  status: string;
  score: number | null;
  issues_json: JsonValue;
  competitor_gaps_json: JsonValue;
  reddit_json: JsonValue;
  started_at: string;
  completed_at: string | null;
}

export interface GoogleAudit {
  id: number;
  website_id: number;
  status: string;
  score: number | null;
  issues_json: JsonValue;
  robots_json: JsonValue;
  sitemap_json: JsonValue;
  indexing_json: JsonValue;
  pages_json: JsonValue;
  started_at: string;
  completed_at: string | null;
}

export interface WebsiteDetail {
  id: number;
  client_id: number;
  url: string;
  cms_type: string;
  wp_username: string | null;
  connection_status: string;
  created_at: string;
  client: ClientSummary;
  audit_runs: AuditRun[];
  google_audits: GoogleAudit[];
  instagram_audits: Array<{
    id: number;
    website_id: number;
    status: string;
    score: number | null;
    report_json: JsonValue;
    posts_json: JsonValue;
    comments_json: JsonValue;
    messages_json: JsonValue;
    flagged_comments_json: JsonValue;
    started_at: string;
    completed_at: string | null;
  }>;
}

export interface Approval {
  id: number;
  agent_name: string;
  client: ClientSummary | null;
  payload_json: JsonValue;
  status: string;
  created_at: string;
  resolved_at: string | null;
}

export interface AuditLogResponse {
  entries: Array<{
    id: number;
    agent_name: string;
    client: ClientSummary | null;
    status: string;
    approved_by: string | null;
    created_at: string;
  }>;
  agent_names: string[];
}
