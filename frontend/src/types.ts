export type Role = "citizen" | "employee" | "municipal";

export interface Me {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  is_demo: boolean;
  is_admin: boolean;
  profile: Record<string, unknown>;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: Me;
}

export interface Streetlight {
  id: string;
  code: string;
  location_name: string;
  ward: string;
  category: string;
  status: string;
  latitude: number | null;
  longitude: number | null;
  installed_year: number | null;
  last_fault_at: string | null;
  last_repair_at: string | null;
  open_complaints: number;
  created_at: string | null;
  official_asset_id?: string | null;
  municipality?: string | null;
  street_name?: string | null;
  asset_type?: string | null;
  wattage?: number | null;
  installation_date?: string | null;
  source_dataset_id?: string | null;
  source_record_id?: string | null;
  data_quality_status?: string;
  verification_status?: string;
  last_verified_at?: string | null;
  is_demo?: boolean;
  original_attributes?: Record<string, unknown> | null;
}

export interface Complaint {
  id: string;
  code: string;
  citizen_id: string;
  citizen_name?: string | null;
  citizen_email?: string | null;
  streetlight_id: string;
  streetlight_code?: string | null;
  streetlight_location?: string | null;
  description: string;
  category: string;
  priority: string;
  language: string;
  location_text: string;
  latitude: number | null;
  longitude: number | null;
  photo_url?: string | null;
  status: string;
  duplicate_of?: string | null;
  task_id: string | null;
  task_code?: string | null;
  task_status?: string | null;
  assigned_employee?: string | null;
  assigned_employee_id?: string | null;
  created_at: string | null;
  updated_at: string | null;
  history?: HistoryEvent[];
}

export interface HistoryEvent {
  at: string | null;
  type: string;
  title: string;
  detail: string;
}

export interface TaskAttempt {
  id: string;
  employee_id: string;
  employee_name?: string | null;
  status: string;
  attempt_no: number;
  assigned_at: string | null;
  responded_at: string | null;
  rejection_reason?: string | null;
}

export interface TaskEvidence {
  id: string;
  file_name: string;
  file_url: string;
  mime_type: string;
  size_bytes: number;
  assessment_status: string;
  verification_status: string;
  ai_assessment?: string | null;
  created_at: string;
  verified_at?: string | null;
}

export interface Task {
  id: string;
  code: string;
  complaint_id: string;
  complaint_code?: string | null;
  streetlight_id: string;
  streetlight_code?: string | null;
  streetlight_location?: string | null;
  priority: string;
  status: string;
  assigned_user_id: string | null;
  assigned_employee?: string | null;
  active_assignment_id?: string | null;
  attempts: TaskAttempt[];
  attempt_count: number;
  completion_notes?: string | null;
  due_at: string | null;
  created_at: string;
  updated_at: string;
  evidence: TaskEvidence[];
  complaint?: Complaint;
}

export interface Employee {
  id: string;
  user_id: string;
  employee_code: string;
  full_name: string;
  email: string;
  department: string;
  skills: string[];
  service_area: string;
  latitude: number | null;
  longitude: number | null;
  availability: string;
  max_active_tasks: number;
  active_tasks: number;
  completed_tasks: number;
  rejected_tasks: number;
  pending_leave_requests: number;
  is_demo: boolean;
  recent_assignments: {
    task_code: string | null;
    status: string;
    rejection_reason: string | null;
    assigned_at: string | null;
  }[];
  assignment_history?: {
    task_code: string | null;
    attempt_no: number;
    status: string;
    reason: string | null;
    responded_at: string | null;
  }[];
}

export interface LeaveRequest {
  id: string;
  employee_id: string;
  employee_name?: string | null;
  start_date: string;
  end_date: string;
  reason: string;
  status: string;
  email_status: string;
  created_at: string;
  decided_by?: string | null;
  decided_at?: string | null;
  decision_note?: string | null;
}

export interface Notification {
  id: string;
  type: string;
  title: string;
  message: string;
  entity_type?: string | null;
  entity_id?: string | null;
  is_read: boolean;
  created_at: string;
}

export interface Analytics {
  overview: {
    total_streetlights: number;
    working: number;
    faulty: number;
    maintenance: number;
    unverified: number;
    inactive: number;
    pending_complaints: number;
    verified_tasks: number;
    total_employees: number;
    available_employees: number;
    assigned_employees: number;
    total_complaints: number;
    total_tasks: number;
  };
  streetlight_status: { name: string; count: number }[];
  fault_reports_over_time: { day: string; count: number }[];
  task_completion_trend: { day: string; count: number }[];
  pending_maintenance: { name: string; count: number }[];
  employee_task_distribution: { name: string; count: number }[];
  fault_categories: { name: string; count: number }[];
  complaint_priorities: { name: string; count: number }[];
  filters: Record<string, string | null>;
}

export interface ChatResponse {
  reply: string;
  mode: "gemini" | "fallback";
  tool_calls: { name?: string; ok?: boolean }[];
  complaint_id?: string | null;
  task_id?: string | null;
  conversation_id: string;
  tool_executions: ToolExecution[];
  status: "completed" | "error";
  pending_approval?: PendingApproval | null;
}

export interface ToolExecution {
  id: string;
  tool_name: string;
  execution_status: string;
  input_arguments?: Record<string, unknown> | null;
  result_summary?: string | null;
  error_message?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
}

export interface PendingApproval {
  id: string;
  kind: "verification" | "leave_decision" | "leave_email";
  user_id: string;
  conversation_id: string | null;
  created_turn: number;
  payload: Record<string, unknown>;
  summary: string;
  created_at: string;
}

export interface ConversationSummary {
  id: string;
  title: string;
  role: string;
  status: string;
  turn_count: number;
  message_count?: number;
  created_at: string;
  updated_at: string;
}

export interface ConversationMessage {
  id: string;
  role: string;
  content: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface ConversationDetail {
  conversation: ConversationSummary;
  messages: ConversationMessage[];
  tool_executions: ToolExecution[];
}

export interface AgentStatus {
  gemini_configured: boolean;
  gemini_model: string;
  mode: "gemini" | "fallback";
  persistence: string;
  smtp_enabled: boolean;
  verification_mode: string;
  tool_limits: Record<string, number>;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  mode?: "gemini" | "fallback";
  tool_executions?: ToolExecution[];
  pending_approval?: PendingApproval | null;
  status?: "completed" | "error";
}

export interface VerificationRecord {
  id: string;
  streetlight_id: string;
  verified_by: string;
  verified_by_name?: string | null;
  kind: string;
  status: string;
  notes?: string | null;
  evidence_url?: string | null;
  created_at: string | null;
  verified_at: string | null;
}

export interface StatusHistoryEvent {
  id: string;
  streetlight_id: string;
  old_status: string | null;
  new_status: string | null;
  reason?: string | null;
  actor_id?: string | null;
  actor_name?: string | null;
  source: string;
  created_at: string | null;
}

export interface DatasetSource {
  id: string;
  name: string;
  dataset_name: string | null;
  publisher: string | null;
  source_url: string | null;
  license: string | null;
  coverage: string | null;
  retrieval_date: string | null;
  is_official: boolean;
  is_demo: boolean;
  notes: string | null;
  import_count: number;
  last_import_at: string | null;
  created_at: string | null;
}

export interface DatasetImport {
  id: string;
  source_id: string;
  source_name: string | null;
  filename: string;
  file_type: string;
  uploaded_by: string | null;
  status: string;
  total_records: number;
  valid_count: number;
  invalid_count: number;
  duplicate_count: number;
  imported_count: number;
  rejected_count: number;
  summary: {
    counts: {
      total: number;
      valid: number;
      invalid: number;
      duplicate: number;
      importable: number;
    };
    errors: { kind: string; line: number; record_id: string | null; errors: string[] }[];
    samples: Record<string, unknown>[];
  } | null;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  rolled_back_at: string | null;
  created_at: string | null;
}

export interface Provenance {
  streetlight: Streetlight;
  source: DatasetSource | null;
  verifications: VerificationRecord[];
  status_history: StatusHistoryEvent[];
  imports: DatasetImport[];
}