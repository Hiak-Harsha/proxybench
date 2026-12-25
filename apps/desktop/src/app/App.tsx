import { FormEvent, useCallback, useEffect, useState } from "react";
import { Command, RefreshCw } from "lucide-react";
import { RiskBadge, StatusBadge } from "../components/Badges";
import { CommandPalette } from "../components/CommandPalette";
import { ApprovalsView } from "../features/approvals/ApprovalsView";
import { CommandCenterView } from "../features/command-center/CommandCenterView";
import { ExecutionView } from "../features/execution/ExecutionView";
import { SchedulesView } from "../features/schedules/SchedulesView";
import { SettingsView } from "../features/settings/SettingsView";
import { WorkflowsView } from "../features/workflows/WorkflowsView";
import { api } from "../services/api";
import type {
  AIUsageRecord,
  ApprovalRequest,
  AppView,
  CapabilitySpec,
  ConnectorStatus,
  HealthResponse,
  NexusSettings,
  ScheduledTaskRecord,
  TaskRecord,
  WorkflowRecord,
} from "../types";

export function App() {
  const [view, setView] = useState<AppView>("dashboard");
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [tasks, setTasks] = useState<TaskRecord[]>([]);
  const [selectedTask, setSelectedTask] = useState<TaskRecord | null>(null);
  const [approvals, setApprovals] = useState<ApprovalRequest[]>([]);
  const [workflows, setWorkflows] = useState<WorkflowRecord[]>([]);
  const [schedules, setSchedules] = useState<ScheduledTaskRecord[]>([]);
  const [capabilities, setCapabilities] = useState<CapabilitySpec[]>([]);
  const [connectors, setConnectors] = useState<ConnectorStatus[]>([]);
  const [aiUsage, setAiUsage] = useState<AIUsageRecord[]>([]);
  const [settings, setSettings] = useState<NexusSettings | null>(null);
  const [initialInstruction, setInitialInstruction] = useState("");
  const [heroInput, setHeroInput] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refreshAll = useCallback(async () => {
    try {
      const [h, t, a, w, sch, c, conn, usage, s] = await Promise.all([
        api.health(),
        api.tasks(),
        api.approvals(),
        api.workflows(),
        api.schedules(),
        api.capabilities(),
        api.connectors(),
        api.aiUsage(),
        api.settings(),
      ]);
      setHealth(h);
      setTasks(t.tasks);
      setApprovals(a.approvals);
      setWorkflows(w.workflows);
      setSchedules(sch.schedules);
      setCapabilities(c.capabilities);
      setConnectors(conn.connectors);
      setAiUsage(usage.records);
      setSettings(s);
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error
          ? `Cannot reach NEXUS backend (127.0.0.1:8765): ${err.message}`
          : "Backend unavailable."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((prev) => !prev);
      } else if (e.key === "Escape") {
        setPaletteOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  async function openTask(taskId: string) {
    try {
      const detail = await api.task(taskId);
      setSelectedTask(detail);
      setView("execution");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load task.");
    }
  }

  function handleHeroSubmit(e: FormEvent) {
    e.preventDefault();
    if (heroInput.trim()) {
      setInitialInstruction(heroInput.trim());
      setHeroInput("");
    }
    setView("command");
  }

  const pendingApprovals = approvals.filter((a) => a.status === "PENDING").length;
  const completedCount = tasks.filter((t) => t.status === "COMPLETED").length;

  const navItems: Array<{ id: AppView; label: string; badge?: number }> = [
    { id: "dashboard", label: "Overview" },
    { id: "command", label: "Command" },
    { id: "execution", label: "Execution" },
    { id: "approvals", label: "Approvals", badge: pendingApprovals || undefined },
    { id: "workflows", label: "Workflows" },
    { id: "schedules", label: "Schedules" },
    { id: "capabilities", label: "Capabilities" },
    { id: "history", label: "History" },
    { id: "settings", label: "Settings" },
  ];

  return (
    <div className="min-h-screen bg-canvas text-ink">
      <div className="nexus-top-rail" aria-hidden="true" />

      <div className="max-w-[1120px] mx-auto px-5 sm:px-6 pt-7 pb-20 flex flex-col gap-12">
        {/* Portfolio-Inspired Hero Card with Graph Grid, Orbs, Live Telemetry & Pill Jump Bar */}
        <header className="nexus-hero px-7 sm:px-11 pt-10 sm:pt-12 pb-6 flex flex-col gap-7">
          <div className="nexus-orb nexus-orb-a" aria-hidden="true" />
          <div className="nexus-orb nexus-orb-b" aria-hidden="true" />

          <div className="grid grid-cols-1 lg:grid-cols-[1.55fr_0.85fr] gap-9 items-start">
            <div className="flex flex-col gap-3.5">
              <div className="flex items-center flex-wrap gap-2.5">
                <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-ink-muted">
                  Universal AI Automation Environment
                </span>
                <span className="nexus-pill-live">
                  <span className="nexus-live-dot" />
                  {health?.status === "ok" ? "Local Engine Live" : "Connecting"}
                </span>
              </div>

              <h1 className="font-serif text-[clamp(2.4rem,4.6vw,3.45rem)] font-semibold leading-[1.04] tracking-[-0.03em] text-ink">
                ProxyBench
              </h1>

              <p className="text-[12px] font-mono text-ink-muted -mt-2">
                codename: nexus · local-first workbench
              </p>

              <p className="text-[17px] font-medium text-ink-muted max-w-[54ch] leading-[1.48]">
                AI decides what needs to be done; deterministic workers execute, recover, and verify every result.
              </p>

              <p className="text-[14px] text-ink-muted max-w-[60ch] leading-[1.65]">
                Local-first automation across files, PDF intelligence, Playwright browsers, Windows UI Automation, and scheduled workflows — gated by L0–L5 policy boundaries and SHA-256 bound approvals.
              </p>

              <form onSubmit={handleHeroSubmit} className="flex flex-wrap items-center gap-2.5 mt-2">
                <input
                  value={heroInput}
                  onChange={(e) => setHeroInput(e.target.value)}
                  placeholder="Organize PDFs, extract tables to Excel, inspect a URL…"
                  className="flex-1 min-w-[240px] nexus-input px-4 py-2.5 text-sm rounded-full"
                />
                <button
                  type="submit"
                  className="px-5 py-2.5 rounded-full bg-ink hover:bg-accent text-white text-[13px] font-semibold transition-all shadow-[0_6px_18px_rgba(28,27,25,0.14)]"
                >
                  Delegate Task ↗
                </button>
                <button
                  type="button"
                  onClick={() => setPaletteOpen(true)}
                  className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-full bg-accent-soft border border-accent/25 text-accent text-[13px] font-semibold hover:bg-accent hover:text-white transition-all"
                >
                  <Command className="w-3.5 h-3.5" />
                  ⌘K
                </button>
              </form>
            </div>

            <aside className="nexus-snapshot flex flex-col gap-3.5" aria-label="Live telemetry snapshot">
              <div className="flex items-center justify-between border-b border-line/70 pb-2.5 text-[11px] font-bold uppercase tracking-[0.12em] text-accent">
                <span>Live Telemetry</span>
                <span className="font-mono text-[10px] font-medium normal-case tracking-normal text-ink-muted">
                  127.0.0.1:8765
                </span>
              </div>

              <div className="grid grid-cols-2 gap-2.5">
                <div className="nexus-snap-box flex flex-col">
                  <span className="font-serif text-[1.75rem] font-semibold leading-tight text-ink tabular-nums">
                    {health?.stats.total_tasks ?? 0}
                  </span>
                  <span className="text-[11px] font-semibold text-ink-muted">Total Tasks</span>
                </div>
                <div className="nexus-snap-box flex flex-col">
                  <span className="font-serif text-[1.75rem] font-semibold leading-tight text-success tabular-nums">
                    {completedCount}
                  </span>
                  <span className="text-[11px] font-semibold text-ink-muted">Verified Done</span>
                </div>
                <div className="nexus-snap-box flex flex-col">
                  <span className="font-serif text-[1.75rem] font-semibold leading-tight text-ink tabular-nums">
                    {capabilities.length}
                  </span>
                  <span className="text-[11px] font-semibold text-ink-muted">Capabilities</span>
                </div>
                <div className="nexus-snap-box flex flex-col">
                  <span className="font-serif text-[1.75rem] font-semibold leading-tight text-ink tabular-nums">
                    {pendingApprovals}
                  </span>
                  <span className="text-[11px] font-semibold text-ink-muted">Approvals Due</span>
                </div>
              </div>

              <p className="text-[11.5px] text-ink-muted leading-snug">
                Ollama Local:{" "}
                <strong className={health?.ollama.available ? "text-success" : "text-warning"}>
                  {health?.ollama.available ? "Ready" : "Unavailable"}
                </strong>{" "}
                · SQLite WAL · DPAPI Vault
              </p>
            </aside>
          </div>

          <nav
            className="flex flex-wrap items-center gap-2 pt-4 border-t border-line/70"
            aria-label="Workspace sections"
          >
            <span className="text-[11px] font-bold uppercase tracking-[0.1em] text-ink-muted mr-1.5">
              Explore
            </span>
            {navItems.map((item) => {
              const active = view === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setView(item.id)}
                  className={`nexus-pill-btn inline-flex items-center gap-1.5 ${
                    active ? "nexus-pill-btn-active" : ""
                  }`}
                >
                  {item.label}
                  {item.badge !== undefined && (
                    <span
                      className={`font-mono text-[10px] px-1.5 rounded-full ${
                        active ? "bg-white/25 text-white" : "bg-amber-100 text-amber-900"
                      }`}
                    >
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </header>

        {error && (
          <div className="nexus-card p-4 border-red-200 bg-red-50 flex items-center justify-between gap-4">
            <p className="text-sm text-danger font-medium">{error}</p>
            <button
              type="button"
              onClick={() => void refreshAll()}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-surface border border-line text-xs font-semibold"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Retry
            </button>
          </div>
        )}

        <main className="flex flex-col gap-12">
          {loading ? (
            <div className="nexus-card p-12 text-center text-sm text-ink-muted">
              Connecting to local orchestration engine…
            </div>
          ) : view === "dashboard" ? (
            <>
              {/* Recent Tasks Section */}
              <section className="flex flex-col gap-5">
                <div className="border-b border-line pb-3.5 flex flex-wrap items-end justify-between gap-2">
                  <div>
                    <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-accent">
                      Recent Activity
                    </span>
                    <h2 className="text-[2rem] font-semibold text-ink leading-tight">
                      Execution Feed
                    </h2>
                  </div>
                  <button
                    type="button"
                    onClick={() => setView("history")}
                    className="nexus-pill-btn"
                  >
                    All History ({tasks.length})
                  </button>
                </div>

                {tasks.length === 0 ? (
                  <div className="nexus-card p-10 text-center space-y-2">
                    <p className="font-serif text-xl text-ink">No tasks executed yet</p>
                    <p className="text-sm text-ink-muted">
                      Add an approved directory in{" "}
                      <button
                        type="button"
                        onClick={() => setView("settings")}
                        className="font-semibold text-accent underline underline-offset-2"
                      >
                        Settings
                      </button>{" "}
                      and delegate your first automation above.
                    </p>
                  </div>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                    {tasks.slice(0, 6).map((t) => (
                      <button
                        key={t.id}
                        type="button"
                        onClick={() => void openTask(t.id)}
                        className="nexus-card nexus-card-interactive p-5 text-left flex flex-col gap-3"
                      >
                        <div className="flex items-start justify-between gap-3">
                          <h3 className="text-lg font-semibold text-ink leading-snug line-clamp-2">
                            {t.instruction}
                          </h3>
                          <StatusBadge status={t.status} />
                        </div>
                        <div className="flex flex-wrap items-center gap-2 mt-auto pt-2 border-t border-line/70">
                          <span className="nexus-tag">{t.planner_mode}</span>
                          <span className="font-mono text-[11px] text-ink-muted truncate">
                            {t.root_path}
                          </span>
                        </div>
                      </button>
                    ))}
                  </div>
                )}
              </section>

              {/* Featured Capabilities Grid */}
              <section className="flex flex-col gap-5">
                <div className="border-b border-line pb-3.5">
                  <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-accent">
                    Registered Workers
                  </span>
                  <h2 className="text-[2rem] font-semibold text-ink leading-tight">
                    Automation Capabilities
                  </h2>
                  <p className="text-[14px] text-ink-muted">
                    Deterministic engines for files, PDF intelligence, Playwright browsers, and Windows UI Automation.
                  </p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
                  {capabilities.slice(0, 6).map((cap) => (
                    <div key={cap.id} className="nexus-card nexus-card-interactive p-5 flex flex-col gap-2.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="nexus-tag uppercase">{cap.category}</span>
                        <RiskBadge level={cap.risk_level} />
                      </div>
                      <h3 className="text-xl font-semibold text-ink leading-snug">{cap.name}</h3>
                      <p className="text-[13px] text-ink-muted leading-relaxed">{cap.description}</p>
                      <span className="font-mono text-[11px] text-ink-muted mt-auto pt-2 border-t border-line/70">
                        {cap.id}
                      </span>
                    </div>
                  ))}
                </div>
              </section>
            </>
          ) : view === "command" ? (
            <CommandCenterView
              settings={settings}
              initialInstruction={initialInstruction}
              onTaskCreated={(t) => {
                setSelectedTask(t);
                void refreshAll();
                setView("execution");
              }}
              onOpenSettings={() => setView("settings")}
            />
          ) : view === "execution" ? (
            <ExecutionView
              task={selectedTask}
              onTaskUpdated={(t) => {
                setSelectedTask(t);
                void refreshAll();
              }}
              onOpenApprovals={() => setView("approvals")}
              onWorkflowSaved={() => {
                void refreshAll();
                setView("workflows");
              }}
            />
          ) : view === "approvals" ? (
            <ApprovalsView
              approvals={approvals}
              onDecision={(task) => {
                void refreshAll();
                if (task) {
                  setSelectedTask(task);
                  setView("execution");
                }
              }}
            />
          ) : view === "workflows" ? (
            <WorkflowsView
              workflows={workflows}
              settings={settings}
              onChanged={() => void refreshAll()}
              onTaskCreated={(t) => {
                setSelectedTask(t);
                void refreshAll();
                setView("execution");
              }}
            />
          ) : view === "schedules" ? (
            <SchedulesView
              schedules={schedules}
              settings={settings}
              onChanged={() => void refreshAll()}
            />
          ) : view === "capabilities" ? (
            <div className="space-y-6">
              <div className="border-b border-line pb-3.5">
                <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-accent">
                  Registry & Gateway
                </span>
                <h2 className="text-[2rem] font-semibold text-ink">Capabilities & AI Providers</h2>
              </div>
              <div className="nexus-card p-5 flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h3 className="text-xl font-semibold text-ink">Local Ollama Provider</h3>
                  <p className="font-mono text-xs text-ink-muted mt-0.5">
                    {health?.ollama.base_url} · Models: {health?.ollama.models.join(", ") || "none"}
                  </p>
                </div>
                <span className="nexus-pill-live">
                  <span className="nexus-live-dot" />
                  {health?.ollama.available ? "Connected" : "Offline"}
                </span>
              </div>

              {connectors.length > 0 && (
                <div className="space-y-3">
                  <h3 className="text-lg font-semibold text-ink">External Connectors</h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                    {connectors.map((conn) => (
                      <div key={conn.id} className="nexus-card p-5 space-y-2">
                        <div className="flex items-center justify-between gap-2">
                          <span className="nexus-tag uppercase">{conn.category}</span>
                          <span
                            className={`text-xs px-2.5 py-0.5 rounded-full border ${
                              conn.connected
                                ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                                : "bg-stone-100 text-stone-600 border-stone-200"
                            }`}
                          >
                            {conn.connected ? "Connected" : conn.requires_auth ? "Token Optional" : "Ready"}
                          </span>
                        </div>
                        <h4 className="text-lg font-semibold text-ink">{conn.name}</h4>
                        <p className="font-mono text-[11px] text-ink-muted">
                          {conn.capabilities.join(", ")}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="space-y-3">
                <h3 className="text-lg font-semibold text-ink">Registered Capabilities ({capabilities.length})</h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                  {capabilities.map((cap) => (
                    <div key={cap.id} className="nexus-card nexus-card-interactive p-5 space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-xs text-ink-muted">{cap.id}</span>
                        <RiskBadge level={cap.risk_level} />
                      </div>
                      <h4 className="text-xl font-semibold text-ink">{cap.name}</h4>
                      <p className="text-[13px] text-ink-muted">{cap.description}</p>
                    </div>
                  ))}
                </div>
              </div>

              <div className="space-y-3">
                <h3 className="text-lg font-semibold text-ink">AI Gateway Usage Telemetry</h3>
                {aiUsage.length === 0 ? (
                  <div className="nexus-card p-6 text-sm text-ink-muted">
                    No model calls recorded yet.
                  </div>
                ) : (
                  <div className="nexus-card overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-line text-ink-muted uppercase font-mono">
                        <tr>
                          <th className="px-4 py-2.5">Provider</th>
                          <th className="px-4 py-2.5">Model</th>
                          <th className="px-4 py-2.5">Purpose</th>
                          <th className="px-4 py-2.5">Tokens</th>
                          <th className="px-4 py-2.5">Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-line">
                        {aiUsage.slice(0, 15).map((u) => (
                          <tr key={u.id}>
                            <td className="px-4 py-2 font-mono">{u.provider}</td>
                            <td className="px-4 py-2 font-mono">{u.model}</td>
                            <td className="px-4 py-2">{u.purpose}</td>
                            <td className="px-4 py-2 font-mono tabular-nums">
                              {u.prompt_tokens + u.completion_tokens}
                            </td>
                            <td className="px-4 py-2">
                              <span className={u.succeeded ? "text-success" : "text-danger"}>
                                {u.succeeded ? "OK" : "Error"}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          ) : view === "history" ? (
            <div className="space-y-5">
              <div className="border-b border-line pb-3.5">
                <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-accent">
                  Audit Trail
                </span>
                <h2 className="text-[2rem] font-semibold text-ink">Task History</h2>
              </div>
              {tasks.length === 0 ? (
                <div className="nexus-card p-10 text-center text-sm text-ink-muted">
                  No task history yet.
                </div>
              ) : (
                <div className="grid grid-cols-1 gap-3">
                  {tasks.map((t) => (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => void openTask(t.id)}
                      className="nexus-card nexus-card-interactive px-5 py-4 flex items-center justify-between gap-4 text-left"
                    >
                      <div className="min-w-0">
                        <p className="text-base font-semibold text-ink truncate">{t.instruction}</p>
                        <p className="text-xs font-mono text-ink-muted mt-0.5 truncate">
                          {t.planner_mode} · {t.root_path}
                        </p>
                      </div>
                      <StatusBadge status={t.status} />
                    </button>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <SettingsView
              settings={settings}
              onSaved={(next) => {
                setSettings(next);
                void refreshAll();
              }}
            />
          )}
        </main>

        <footer className="border-t border-line pt-6 flex flex-wrap items-center justify-between gap-3 text-xs text-ink-muted">
          <div>
            <strong className="text-ink">ProxyBench</strong> (nexus) · Local-First Universal Automation Workbench
          </div>
          <div className="flex flex-wrap items-center gap-4 font-mono text-[11px]">
            <span>Ollama: {health?.ollama.available ? "Ready" : "Off"}</span>
            <span>SQLite WAL</span>
            <span>127.0.0.1:8765</span>
          </div>
        </footer>
      </div>

      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        onNavigate={(v) => setView(v)}
        onQuickPrompt={(instr) => {
          setInitialInstruction(instr);
          setView("command");
        }}
      />
    </div>
  );
}
export default App;
