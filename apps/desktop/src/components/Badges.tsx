import type { RiskLevel, TaskStatus } from "../types";

export function StatusBadge({ status }: { status: TaskStatus | string }) {
  const styles: Record<string, string> = {
    COMPLETED: "bg-emerald-50 text-emerald-800 border-emerald-200",
    AWAITING_APPROVAL: "bg-amber-50 text-amber-800 border-amber-200",
    PENDING: "bg-amber-50 text-amber-800 border-amber-200",
    RUNNING: "bg-sky-50 text-sky-800 border-sky-200",
    VERIFYING: "bg-sky-50 text-sky-800 border-sky-200",
    READY: "bg-slate-100 text-slate-700 border-slate-200",
    FAILED: "bg-red-50 text-red-800 border-red-200",
    CANCELLED: "bg-stone-100 text-stone-600 border-stone-200",
    REJECTED: "bg-stone-100 text-stone-600 border-stone-200",
    APPROVED: "bg-emerald-50 text-emerald-800 border-emerald-200",
    PARTIALLY_COMPLETED: "bg-amber-50 text-amber-800 border-amber-200",
    NEEDS_INTERVENTION: "bg-orange-50 text-orange-800 border-orange-200",
  };
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border whitespace-nowrap ${
        styles[status] ?? "bg-stone-100 text-stone-700 border-stone-200"
      }`}
    >
      {status.replace(/_/g, " ")}
    </span>
  );
}

export function RiskBadge({ level }: { level: RiskLevel }) {
  const styles: Record<RiskLevel, string> = {
    L0: "bg-stone-100 text-stone-700 border-stone-200",
    L1: "bg-sky-50 text-sky-800 border-sky-200",
    L2: "bg-amber-50 text-amber-800 border-amber-200",
    L3: "bg-orange-50 text-orange-800 border-orange-200",
    L4: "bg-red-50 text-red-800 border-red-200",
    L5: "bg-red-100 text-red-900 border-red-300",
  };
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-mono font-semibold border ${styles[level]}`}
    >
      {level}
    </span>
  );
}
