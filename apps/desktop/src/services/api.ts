import type {
  AIUsageRecord,
  ApprovalRequest,
  CapabilitySpec,
  ConnectorStatus,
  HealthResponse,
  NexusSettings,
  ScheduledTaskRecord,
  TaskRecord,
  WorkflowRecord,
} from "../types";

const BASE_URL = import.meta.env.VITE_NEXUS_API_URL ?? "";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body.detail) message = body.detail;
    } catch {
      // ignore non-json error body
    }
    throw new Error(message);
  }
  return (await res.json()) as T;
}

export const api = {
  health: () => request<HealthResponse>("/api/v1/health"),
  capabilities: () =>
    request<{ capabilities: CapabilitySpec[] }>("/api/v1/capabilities"),
  connectors: () =>
    request<{ connectors: ConnectorStatus[] }>("/api/v1/connectors"),
  aiUsage: () =>
    request<{ records: AIUsageRecord[] }>("/api/v1/ai/usage"),
  settings: () => request<NexusSettings>("/api/v1/settings"),
  updateSettings: (payload: Partial<NexusSettings>) =>
    request<NexusSettings>("/api/v1/settings", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  tasks: (status?: string) =>
    request<{ tasks: TaskRecord[] }>(
      status ? `/api/v1/tasks?status=${encodeURIComponent(status)}` : "/api/v1/tasks"
    ),
  task: (taskId: string) => request<TaskRecord>(`/api/v1/tasks/${taskId}`),
  createTask: (payload: {
    instruction: string;
    root_path: string;
    auto_approve_l2?: boolean;
    use_llm?: boolean;
  }) =>
    request<TaskRecord>("/api/v1/tasks", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  createAutonomousTask: (payload: {
    goal: string;
    root_path?: string;
    auto_approve_l2?: boolean;
    max_steps?: number;
  }) =>
    request<TaskRecord>("/api/v1/tasks/autonomous", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  executeTask: (taskId: string) =>
    request<TaskRecord>(`/api/v1/tasks/${taskId}/execute`, { method: "POST" }),
  cancelTask: (taskId: string) =>
    request<TaskRecord>(`/api/v1/tasks/${taskId}/cancel`, { method: "POST" }),
  saveWorkflow: (
    taskId: string,
    payload: { name: string; description?: string; category?: string }
  ) =>
    request<WorkflowRecord>(`/api/v1/tasks/${taskId}/save-workflow`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  approvals: (status?: string) =>
    request<{ approvals: ApprovalRequest[] }>(
      status
        ? `/api/v1/approvals?status=${encodeURIComponent(status)}`
        : "/api/v1/approvals"
    ),
  decideApproval: (
    approvalId: string,
    payload: { approved: boolean; note?: string; execute_immediately?: boolean }
  ) =>
    request<{ approval_status: string; task: TaskRecord | null }>(
      `/api/v1/approvals/${approvalId}/decide`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    ),
  workflows: () => request<{ workflows: WorkflowRecord[] }>("/api/v1/workflows"),
  updateWorkflow: (
    workflowId: string,
    payload: { enabled?: boolean; name?: string; description?: string }
  ) =>
    request<WorkflowRecord>(`/api/v1/workflows/${workflowId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteWorkflow: (workflowId: string) =>
    request<{ deleted: boolean }>(`/api/v1/workflows/${workflowId}`, {
      method: "DELETE",
    }),
  cloneWorkflow: (workflowId: string) =>
    request<WorkflowRecord>(`/api/v1/workflows/${workflowId}/clone`, {
      method: "POST",
    }),
  exportWorkflow: (workflowId: string) =>
    request<Record<string, unknown>>(`/api/v1/workflows/${workflowId}/export`),
  runWorkflow: (
    workflowId: string,
    payload: { root_path: string; auto_approve_l2?: boolean; parameters?: Record<string, string> }
  ) =>
    request<TaskRecord>(`/api/v1/workflows/${workflowId}/run`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  previewFiles: (payload: {
    directory: string;
    extensions?: string[];
    recursive?: boolean;
  }) =>
    request<{ directory: string; file_count: number; files: Array<{ name: string; size: number; extension: string }> }>(
      "/api/v1/files/preview",
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    ),
  artifactDownloadUrl: (artifactId: string) =>
    `${BASE_URL}/api/v1/artifacts/${encodeURIComponent(artifactId)}/download`,
  schedules: () => request<{ schedules: ScheduledTaskRecord[] }>("/api/v1/schedules"),
  createSchedule: (payload: {
    name: string;
    instruction: string;
    root_path: string;
    interval_minutes: number;
    auto_approve_l2?: boolean;
  }) =>
    request<ScheduledTaskRecord>("/api/v1/schedules", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateSchedule: (id: string, payload: { enabled?: boolean; interval_minutes?: number }) =>
    request<ScheduledTaskRecord>(`/api/v1/schedules/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteSchedule: (id: string) =>
    request<{ deleted: boolean }>(`/api/v1/schedules/${id}`, { method: "DELETE" }),
  auditExportUrl: () => `${BASE_URL}/api/v1/audit/export`,
  credentials: () => request<{ backend: string; references: string[] }>("/api/v1/security/credentials"),
  storeCredential: (payload: { ref_name: string; secret_value: string }) =>
    request<{ stored: boolean; ref_name: string; backend: string }>("/api/v1/security/credentials", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteCredential: (refName: string) =>
    request<{ deleted: boolean; ref_name: string }>(
      `/api/v1/security/credentials/${encodeURIComponent(refName)}`,
      { method: "DELETE" }
    ),
};
