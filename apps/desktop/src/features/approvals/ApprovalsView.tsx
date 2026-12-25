import { useState } from "react";
import { Check, ShieldCheck, X } from "lucide-react";
import { RiskBadge, StatusBadge } from "../../components/Badges";
import { api } from "../../services/api";
import type { ApprovalRequest, TaskRecord } from "../../types";

export function ApprovalsView({
  approvals,
  onDecision,
}: {
  approvals: ApprovalRequest[];
  onDecision: (task: TaskRecord | null) => void;
}) {
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function decide(approvalId: string, approved: boolean) {
    setError(null);
    setBusyId(approvalId);
    try {
      const res = await api.decideApproval(approvalId, {
        approved,
        execute_immediately: approved,
      });
      onDecision(res.task);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record decision.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <h1 className="text-3xl font-medium text-ink">Approval Center</h1>
        <p className="text-sm text-ink-muted mt-1">
          Every approval is cryptographically bound to the exact capability and normalized parameters via SHA-256.
        </p>
      </div>

      {error && (
        <div className="text-sm text-danger bg-red-50 border border-red-200 rounded-lg px-4 py-2.5">
          {error}
        </div>
      )}

      {approvals.length === 0 ? (
        <div className="nexus-card p-10 text-center">
          <ShieldCheck className="w-8 h-8 text-ink-muted mx-auto mb-3" />
          <p className="text-sm text-ink-muted">No approval requests recorded yet.</p>
        </div>
      ) : (
        <div className="space-y-4">
          {approvals.map((req) => (
            <div key={req.id} className="nexus-card p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <RiskBadge level={req.risk_level} />
                    <span className="font-mono text-xs text-ink-muted">{req.capability_id}</span>
                    <StatusBadge status={req.status} />
                  </div>
                  <h3 className="text-lg font-medium text-ink mt-1.5">
                    {req.task_instruction || "Gated automation action"}
                  </h3>
                  <p className="text-sm text-ink-muted mt-0.5">{req.reason}</p>
                </div>

                {req.status === "PENDING" && (
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={busyId === req.id}
                      onClick={() => decide(req.id, false)}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-red-200 text-danger bg-red-50/60 hover:bg-red-50 text-sm font-medium disabled:opacity-50"
                    >
                      <X className="w-4 h-4" />
                      Reject
                    </button>
                    <button
                      type="button"
                      disabled={busyId === req.id}
                      onClick={() => decide(req.id, true)}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-accent hover:bg-accent-hover text-white text-sm font-medium disabled:opacity-50"
                    >
                      <Check className="w-4 h-4" />
                      Approve & Run
                    </button>
                  </div>
                )}
              </div>

              <div className="bg-surface-muted rounded-lg p-3.5 space-y-1.5 text-xs">
                <div className="font-mono text-ink-muted break-all">
                  params_hash: {req.params_hash}
                </div>
                <pre className="font-mono text-[11px] text-ink overflow-x-auto max-h-40">
                  {JSON.stringify(req.preview, null, 2)}
                </pre>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
