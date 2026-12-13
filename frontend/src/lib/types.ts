export type UserRole = "admin" | "investigator" | "viewer";

export type DataClass = "synthetic" | "real" | "unknown";

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
}

export interface UserProfile {
  id: string;
  email: string;
  officer_id: string | null;
  organisation: string | null;
  role: UserRole;
  active: boolean;
  mfa_enabled: boolean;
  is_demo: boolean;
}

export interface CaseSettings {
  dateOrder: string;
  ocrLangs: string;
  audioMaxSec: number;
  windowN: number;
  windowStep: number;
}

export interface CaseCreatePayload {
  title?: string;
  description?: string;
  data_class: DataClass;
  tz: string;
  settings: Partial<CaseSettings>;
}

export interface CaseItem {
  id: string;
  case_number: string;
  title: string | null;
  description: string | null;
  status: string;
  data_class: DataClass;
  tz: string;
  settings: CaseSettings;
  created_at: string;
  updated_at: string;
  created_by: string | null;
}

export interface JobStatusDetail {
  code: string;
  job_status: string;
  evidence_status: string;
  label: string;
  severity: string;
}

export interface JobItem {
  id: string;
  type: string;
  case_id: string;
  payload: Record<string, unknown>;
  status: "queued" | "running" | "done" | "retry" | "failed";
  attempts: number;
  created_at: string;
  claimed_at: string | null;
  error: string | null;
  result_status: string | null;
  status_detail: JobStatusDetail | null;
}

export interface EvidenceItem {
  id: string;
  case_id: string;
  original_filename: string;
  file_type: string;
  mime_type: string | null;
  file_size: number | null;
  sha256_hash: string;
  source_label: string | null;
  uploader_id: string | null;
  parent_evidence_id: string | null;
  kind: string | null;
  uploaded_at: string;
  processing_status: string;
}

export interface EvidenceUploadResult {
  evidence_id: string;
  case_id: string;
  original_filename: string;
  stored_path: string;
  sha256_hash: string;
  file_size: number;
  deduplicated: boolean;
  file_type: string | null;
  source_label: string | null;
  uploader_id: string | null;
  parent_evidence_id: string | null;
  kind: string | null;
  processing_status: string;
  children: EvidenceUploadResult[];
}

export interface CustodyEventItem {
  id: string;
  evidence_id: string;
  seq: number;
  action: string;
  actor_id: string | null;
  details: Record<string, unknown>;
  prev_hash: string;
  event_hash: string;
  timestamp: string;
}

export interface CustodyVerifyResult {
  valid: boolean;
  evidence_id: string;
  event_count: number;
  head_hash: string | null;
  failed_event_id: string | null;
  failed_seq: number | null;
}
