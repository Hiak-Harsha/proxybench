export type TaskStatus =
  | "RECEIVED"
  | "UNDERSTANDING"
  | "PLANNING"
  | "POLICY_CHECK"
  | "AWAITING_APPROVAL"
  | "READY"
  | "RUNNING"
  | "VERIFYING"
  | "COMPLETED"
  | "PARTIALLY_COMPLETED"
  | "FAILED"
  | "NEEDS_INTERVENTION"
  | "CANCELLED";

export type RiskLevel = "L0" | "L1" | "L2" | "L3" | "L4" | "L5";

export interface HealthResponse {
  status: string;
  version: string;
  database: string;
  ollama: {
    provider: string;
    available: boolean;
    base_url: string;
    models: string[];
    default_model: string;
    error?: string;
  };
  stats: {
    total_tasks: number;
    pending_approvals: number;
    workflows: number;
  };
  approved_roots_count: number;
}

export interface CapabilitySpec {
  id: string;
  name: string;
  description: string;
  version: string;
  risk_level: RiskLevel;
  timeout_seconds: number;
  idempotent: boolean;
  requires_root_path: boolean;
  category: string;
}

export interface ConnectorStatus {
  id: string;
  name: string;
  category: string;
  connected: boolean;
  requires_auth: boolean;
  capabilities: string[];
  details: Record<string, unknown>;
}

export interface AIUsageRecord {
  id: string;
  provider: string;
  model: string;
  purpose: string;
  succeeded: boolean;
  local_only: boolean;
  prompt_tokens: number;
  completion_tokens: number;
  created_at: string | null;
}

export interface TaskStep {
  id: string;
  step_index: number;
  capability_id: string;
  title: string;
  risk_level: RiskLevel;
  status: string;
  params: Record<string, unknown>;
  depends_on: string[];
  output: Record<string, unknown>;
  error_classification: string | null;
  error_message: string | null;
  started_at: string | null;
  finished_at: string | null;
}

export interface ApprovalRequest {
  id: string;
  task_id: string;
  task_instruction?: string;
  step_id: string;
  capability_id: string;
  risk_level: RiskLevel;
  params_hash: string;
  reason: string;
  status: string;
  preview: Record<string, unknown>;
  decision_note: string | null;
  created_at: string | null;
  decided_at: string | null;
}

export interface VerificationResult {
  id: string;
  step_id: string;
  verifier: string;
  passed: boolean;
  evidence: Record<string, unknown>;
  checked_at: string | null;
}

export interface Checkpoint {
  id: string;
  step_id: string | null;
  phase: string;
  state: Record<string, unknown>;
  created_at: string | null;
}

export interface ExecutionEvent {
  id: number;
  step_id: string | null;
  event_type: string;
  level: string;
  message: string;
  payload: Record<string, unknown>;
  created_at: string | null;
}

export interface ArtifactItem {
  id: string;
  name: string;
  kind: string;
  path: string;
  created_at: string | null;
}

export interface TaskRecord {
  id: string;
  instruction: string;
  status: TaskStatus;
  root_path: string;
  planner_mode: string;
  workflow_id: string | null;
  idempotency_key: string;
  error_message: string | null;
  summary: {
    completed_steps?: number;
    failed_steps?: number;
    total_steps?: number;
    highlights?: string[];
  };
  created_at: string | null;
  updated_at: string | null;
  plan?: Record<string, unknown>;
  steps?: TaskStep[];
  approvals?: ApprovalRequest[];
  verifications?: VerificationResult[];
  checkpoints?: Checkpoint[];
  artifacts?: ArtifactItem[];
  events?: ExecutionEvent[];
}

export interface WorkflowRecord {
  id: string;
  name: string;
  description: string;
  category: string;
  enabled: boolean;
  version: number;
  instruction_template: string;
  parameters: Array<Record<string, unknown>>;
  steps: Array<Record<string, unknown>>;
  created_at: string | null;
}

export interface NexusSettings {
  approved_roots: string[];
  allow_cloud_ai: boolean;
  ollama_model: string;
  ollama_base_url: string;
}

export interface ScheduledTaskRecord {
  id: string;
  name: string;
  instruction: string;
  root_path: string;
  interval_minutes: number;
  auto_approve_l2: boolean;
  enabled: boolean;
  last_task_id: string | null;
  last_run_at: string | null;
  created_at: string | null;
}

export type AppView =
  | "dashboard"
  | "command"
  | "execution"
  | "approvals"
  | "workflows"
  | "schedules"
  | "capabilities"
  | "history"
  | "settings";
