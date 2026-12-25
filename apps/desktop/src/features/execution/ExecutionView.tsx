import { useState } from "react";
import { BookmarkPlus, CheckCircle2, Download, Play, ShieldCheck, XCircle } from "lucide-react";
import { RiskBadge, StatusBadge } from "../../components/Badges";
import { api } from "../../services/api";
import type { TaskRecord } from "../../types";

export function ExecutionView({
  task,
  onTaskUpdated,
  onOpenApprovals,
  onWorkflowSaved,
}: {
  task: TaskRecord | null;
  onTaskUpdated: (task: TaskRecord) => void;
  onOpenApprovals: () => void;
  onWorkflowSaved: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showSaveModal, setShowSaveModal] = useState(false);
  const [wfName, setWfName] = useState("");
  const [wfDesc, setWfDesc] = useState("");

  if (!task) {
    return (
      <div className="nexus-card p-10 text-center max-w-2xl">
        <h2 className="text-2xl font-medium text-ink">No task selected</h2>
        <p className="text-sm text-ink-muted mt-2">
          Submit a task from the Command Center or select a past run from History to inspect its steps, checkpoints, and verification evidence.
        </p>
      </div>
    );
  }

  async function runAction(fn: () => Promise<TaskRecord>) {
    setError(null);
    setBusy(true);
    try {
      const updated = await fn();
      onTaskUpdated(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Action failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handleSaveWorkflow() {
    if (!wfName.trim()) return;
    setError(null);
    setBusy(true);
    try {
      await api.saveWorkflow(task!.id, { name: wfName.trim(), description: wfDesc.trim() });
      setShowSaveModal(false);
      setWfName("");
      setWfDesc("");
      onWorkflowSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save workflow.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6 max-w-5xl">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-3xl font-medium text-ink">Execution Workspace</h1>
            <StatusBadge status={task.status} />
          </div>
          <p className="text-sm text-ink mt-2">{task.instruction}</p>
          <p className="text-xs font-mono text-ink-muted mt-1">
            ID: {task.id} · Planner: {task.planner_mode} · Root: {task.root_path}
          </p>
        </div>

        <div className="flex items-center gap-2">
          {task.status === "AWAITING_APPROVAL" && (
            <button
              type="button"
              onClick={onOpenApprovals}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-amber-600 hover:bg-amber-700 text-white text-sm font-medium"
            >
              <ShieldCheck className="w-4 h-4" />
              Review Approval
            </button>
          )}
          {task.status === "READY" && (
            <button
              type="button"
              disabled={busy}
              onClick={() => runAction(() => api.executeTask(task.id))}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-accent hover:bg-accent-hover text-white text-sm font-medium disabled:opacity-50"
            >
              <Play className="w-4 h-4" />
              Execute / Resume
            </button>
          )}
          {task.status === "COMPLETED" && (
            <button
              type="button"
              onClick={() => {
                setWfName(task.instruction.slice(0, 48));
                setShowSaveModal(true);
              }}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-line bg-surface hover:bg-surface-muted text-sm font-medium"
            >
              <BookmarkPlus className="w-4 h-4" />
              Save as Workflow
            </button>
          )}
          {!["COMPLETED", "CANCELLED", "FAILED"].includes(task.status) && (
            <button
              type="button"
              disabled={busy}
              onClick={() => runAction(() => api.cancelTask(task.id))}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-red-200 text-danger bg-red-50/50 hover:bg-red-50 text-sm font-medium disabled:opacity-50"
            >
              <XCircle className="w-4 h-4" />
              Cancel
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="text-sm text-danger bg-red-50 border border-red-200 rounded-lg px-4 py-2.5">
          {error}
        </div>
      )}

      {task.error_message && (
        <div className="text-sm text-danger bg-red-50 border border-red-200 rounded-lg px-4 py-3">
          <strong>Error:</strong> {task.error_message}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-4">
          <h2 className="text-xl font-medium text-ink">Execution Plan & Steps</h2>
          {(task.steps ?? []).map((step) => {
            const verifications = (task.verifications ?? []).filter((v) => v.step_id === step.id);
            return (
              <div key={step.id} className="nexus-card p-5 space-y-3">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-mono text-ink-muted">#{step.step_index + 1}</span>
                      <h3 className="text-base font-medium font-sans text-ink">{step.title}</h3>
                      <RiskBadge level={step.risk_level} />
                    </div>
                    <p className="text-xs font-mono text-ink-muted mt-1">{step.capability_id}</p>
                  </div>
                  <StatusBadge status={step.status} />
                </div>

                {verifications.length > 0 && (
                  <div className="bg-surface-muted rounded-lg p-3 space-y-1">
                    {verifications.map((v) => (
                      <div key={v.id} className="flex items-center justify-between text-xs">
                        <span className="inline-flex items-center gap-1.5 font-medium text-ink">
                          <CheckCircle2 className={`w-3.5 h-3.5 ${v.passed ? "text-success" : "text-danger"}`} />
                          {v.verifier}
                        </span>
                        <span className="font-mono text-ink-muted">
                          {JSON.stringify(v.evidence)}
                        </span>
                      </div>
                    ))}
                  </div>
                )}

                {step.error_message && (
                  <p className="text-xs text-danger font-mono">{step.error_message}</p>
                )}
              </div>
            );
          })}
        </div>

        <div className="space-y-4">
          <h2 className="text-xl font-medium text-ink">Event Timeline</h2>
          <div className="nexus-card p-4 max-h-[420px] overflow-y-auto space-y-3">
            {(task.events ?? []).length === 0 ? (
              <p className="text-xs text-ink-muted">No events recorded yet.</p>
            ) : (
              (task.events ?? []).map((ev) => (
                <div key={ev.id} className="border-l-2 border-line pl-3 py-0.5">
                  <div className="flex items-center justify-between text-[11px] font-mono text-ink-muted">
                    <span>{ev.event_type}</span>
                    <span>{ev.level}</span>
                  </div>
                  <p className="text-xs text-ink mt-0.5">{ev.message}</p>
                </div>
              ))
            )}
          </div>

          {(task.artifacts ?? []).length > 0 && (
            <div className="nexus-card p-4 space-y-3">
              <h3 className="text-base font-medium text-ink">Artifacts & Evidence</h3>
              {(task.artifacts ?? []).map((art) => {
                const url = api.artifactDownloadUrl(art.id);
                return (
                  <div key={art.id} className="space-y-2 border-t border-line first:border-t-0 pt-2 first:pt-0">
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <div className="min-w-0">
                        <p className="font-mono font-medium text-ink truncate">{art.name}</p>
                        <p className="text-[11px] text-ink-muted uppercase">{art.kind}</p>
                      </div>
                      <a
                        href={url}
                        download={art.name}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-line hover:bg-surface-muted text-xs font-medium shrink-0"
                      >
                        <Download className="w-3 h-3" />
                        Open
                      </a>
                    </div>
                    {art.kind === "screenshot" && (
                      <img
                        src={url}
                        alt={art.name}
                        className="w-full rounded-lg border border-line object-cover max-h-48"
                      />
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {showSaveModal && (
        <div
          className="fixed inset-0 z-50 bg-stone-900/30 flex items-center justify-center p-4"
          onClick={() => setShowSaveModal(false)}
          role="dialog"
          aria-modal="true"
        >
          <div className="nexus-card p-6 w-full max-w-md space-y-4 shadow-xl" onClick={(e) => e.stopPropagation()}>
            <h3 className="text-xl font-medium text-ink">Save as Reusable Workflow</h3>
            <div className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-ink-muted mb-1">Workflow Name</label>
                <input
                  value={wfName}
                  onChange={(e) => setWfName(e.target.value)}
                  className="w-full nexus-input px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-ink-muted mb-1">Description</label>
                <textarea
                  rows={2}
                  value={wfDesc}
                  onChange={(e) => setWfDesc(e.target.value)}
                  className="w-full nexus-input px-3 py-2 text-sm resize-none"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowSaveModal(false)}
                className="px-3.5 py-2 rounded-lg border border-line text-sm"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={busy || !wfName.trim()}
                onClick={handleSaveWorkflow}
                className="px-4 py-2 rounded-lg bg-accent hover:bg-accent-hover text-white text-sm font-medium disabled:opacity-50"
              >
                Save Workflow
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
