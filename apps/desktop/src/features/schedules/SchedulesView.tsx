import { FormEvent, useState } from "react";
import { CalendarClock, Plus, Trash2 } from "lucide-react";
import { api } from "../../services/api";
import type { NexusSettings, ScheduledTaskRecord } from "../../types";

export function SchedulesView({
  schedules,
  settings,
  onChanged,
}: {
  schedules: ScheduledTaskRecord[];
  settings: NexusSettings | null;
  onChanged: () => void;
}) {
  const [name, setName] = useState("");
  const [instruction, setInstruction] = useState("Find duplicate files");
  const [rootPath, setRootPath] = useState(settings?.approved_roots[0] ?? "");
  const [interval, setInterval] = useState(60);
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    if (!name.trim() || !instruction.trim() || !rootPath.trim()) {
      setError("Name, instruction, and target directory are required.");
      return;
    }
    setError(null);
    setCreating(true);
    try {
      await api.createSchedule({
        name: name.trim(),
        instruction: instruction.trim(),
        root_path: rootPath.trim(),
        interval_minutes: interval,
      });
      setName("");
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create schedule.");
    } finally {
      setCreating(false);
    }
  }

  async function toggle(s: ScheduledTaskRecord) {
    try {
      await api.updateSchedule(s.id, { enabled: !s.enabled });
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not toggle schedule.");
    }
  }

  async function remove(s: ScheduledTaskRecord) {
    try {
      await api.deleteSchedule(s.id);
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete schedule.");
    }
  }

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <h1 className="text-3xl font-medium text-ink">Scheduled Automations</h1>
        <p className="text-sm text-ink-muted mt-1">
          Recurring background tasks powered by APScheduler and persisted in SQLite.
        </p>
      </div>

      <form onSubmit={handleCreate} className="nexus-card p-6 space-y-4">
        <h2 className="text-lg font-medium text-ink">Create Schedule</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Weekly Duplicate Scan"
            className="nexus-input px-3 py-2 text-sm"
          />
          <input
            type="number"
            min={1}
            max={10080}
            value={interval}
            onChange={(e) => setInterval(Number(e.target.value) || 60)}
            placeholder="Interval (minutes)"
            className="nexus-input px-3 py-2 text-sm font-mono"
          />
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <input
            value={instruction}
            onChange={(e) => setInstruction(e.target.value)}
            placeholder="Instruction"
            className="nexus-input px-3 py-2 text-sm"
          />
          <input
            value={rootPath}
            onChange={(e) => setRootPath(e.target.value)}
            placeholder="Target Directory (Approved Root)"
            className="nexus-input px-3 py-2 text-sm font-mono"
          />
        </div>
        {error && <p className="text-xs text-danger">{error}</p>}
        <div className="flex justify-end">
          <button
            type="submit"
            disabled={creating}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-accent hover:bg-accent-hover text-white text-sm font-medium disabled:opacity-50"
          >
            <Plus className="w-4 h-4" />
            Add Schedule
          </button>
        </div>
      </form>

      {schedules.length === 0 ? (
        <div className="nexus-card p-10 text-center">
          <CalendarClock className="w-8 h-8 text-ink-muted mx-auto mb-2" />
          <p className="text-sm text-ink-muted">No scheduled tasks yet.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {schedules.map((s) => (
            <div key={s.id} className="nexus-card p-4 flex items-center justify-between gap-4">
              <div className="min-w-0">
                <p className="text-sm font-medium text-ink">{s.name}</p>
                <p className="text-xs text-ink-muted truncate">{s.instruction}</p>
                <p className="text-[11px] font-mono text-ink-muted mt-0.5">
                  Every {s.interval_minutes} min · {s.root_path}
                </p>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  onClick={() => void toggle(s)}
                  className={`text-xs px-2.5 py-1 rounded-full border ${
                    s.enabled
                      ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                      : "bg-stone-100 text-stone-600 border-stone-200"
                  }`}
                >
                  {s.enabled ? "Active" : "Paused"}
                </button>
                <button
                  type="button"
                  onClick={() => void remove(s)}
                  className="p-2 rounded-lg text-ink-muted hover:text-danger hover:bg-red-50"
                  aria-label={`Delete ${s.name}`}
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
