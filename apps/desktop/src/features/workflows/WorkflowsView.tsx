import { useState } from "react";
import { Play, Trash2 } from "lucide-react";
import { api } from "../../services/api";
import type { NexusSettings, TaskRecord, WorkflowRecord } from "../../types";

export function WorkflowsView({
  workflows,
  settings,
  onChanged,
  onTaskCreated,
}: {
  workflows: WorkflowRecord[];
  settings: NexusSettings | null;
  onChanged: () => void;
  onTaskCreated: (task: TaskRecord) => void;
}) {
  const [runTarget, setRunTarget] = useState<WorkflowRecord | null>(null);
  const [rootPath, setRootPath] = useState(settings?.approved_roots[0] ?? "");
  const [error, setError] = useState<string | null>(null);

  async function toggleEnabled(wf: WorkflowRecord) {
    setError(null);
    try {
      await api.updateWorkflow(wf.id, { enabled: !wf.enabled });
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update workflow.");
    }
  }

  async function remove(wf: WorkflowRecord) {
    setError(null);
    try {
      await api.deleteWorkflow(wf.id);
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete workflow.");
    }
  }

  async function handleRun() {
    if (!runTarget || !rootPath.trim()) return;
    setError(null);
    try {
      const task = await api.runWorkflow(runTarget.id, { root_path: rootPath.trim() });
      setRunTarget(null);
      onTaskCreated(task);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run workflow.");
    }
  }

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <h1 className="text-3xl font-medium text-ink">Workflow Library</h1>
        <p className="text-sm text-ink-muted mt-1">
          Save successful tasks from the Execution Workspace and rerun them safely on new directories.
        </p>
      </div>

      {error && (
        <div className="text-sm text-danger bg-red-50 border border-red-200 rounded-lg px-4 py-2.5">
          {error}
        </div>
      )}

      {workflows.length === 0 ? (
        <div className="nexus-card p-10 text-center">
          <p className="text-sm text-ink-muted">
            No saved workflows yet. Complete a task and click “Save as Workflow”.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {workflows.map((wf) => (
            <div key={wf.id} className="nexus-card p-5 flex flex-col justify-between gap-4">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-mono uppercase text-ink-muted">{wf.category} · v{wf.version}</span>
                  <button
                    type="button"
                    onClick={() => toggleEnabled(wf)}
                    className={`text-xs px-2.5 py-0.5 rounded-full border ${
                      wf.enabled
                        ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                        : "bg-stone-100 text-stone-600 border-stone-200"
                    }`}
                  >
                    {wf.enabled ? "Enabled" : "Disabled"}
                  </button>
                </div>
                <h3 className="text-lg font-medium text-ink mt-2">{wf.name}</h3>
                <p className="text-xs text-ink-muted mt-1">{wf.description}</p>
              </div>
              <div className="flex items-center justify-between pt-3 border-t border-line">
                <span className="text-xs font-mono text-ink-muted">{wf.steps.length} step(s)</span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => remove(wf)}
                    aria-label={`Delete ${wf.name}`}
                    className="p-2 rounded-lg text-ink-muted hover:text-danger hover:bg-red-50"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                  <button
                    type="button"
                    disabled={!wf.enabled}
                    onClick={() => {
                      setRootPath(settings?.approved_roots[0] ?? "");
                      setRunTarget(wf);
                    }}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-accent hover:bg-accent-hover text-white text-xs font-medium disabled:opacity-40"
                  >
                    <Play className="w-3.5 h-3.5" />
                    Run
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {runTarget && (
        <div
          className="fixed inset-0 z-50 bg-stone-900/30 flex items-center justify-center p-4"
          onClick={() => setRunTarget(null)}
          role="dialog"
          aria-modal="true"
        >
          <div className="nexus-card p-6 w-full max-w-md space-y-4 shadow-xl" onClick={(e) => e.stopPropagation()}>
            <h3 className="text-xl font-medium text-ink">Run “{runTarget.name}”</h3>
            <div>
              <label className="block text-xs font-medium text-ink-muted mb-1">Target Directory</label>
              <input
                value={rootPath}
                onChange={(e) => setRootPath(e.target.value)}
                placeholder="C:\Users\madha\Documents\Batch"
                className="w-full nexus-input px-3 py-2 text-sm font-mono"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setRunTarget(null)} className="px-3.5 py-2 rounded-lg border border-line text-sm">
                Cancel
              </button>
              <button
                type="button"
                disabled={!rootPath.trim()}
                onClick={handleRun}
                className="px-4 py-2 rounded-lg bg-accent text-white text-sm font-medium disabled:opacity-50"
              >
                Start Run
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
