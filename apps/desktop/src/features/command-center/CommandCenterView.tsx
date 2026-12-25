import { FormEvent, useState } from "react";
import { ArrowRight, FileText, FolderSearch, Globe, Play, ShieldAlert, Sparkles } from "lucide-react";
import { api } from "../../services/api";
import type { NexusSettings, TaskRecord } from "../../types";

type ModeTab = "autonomous" | "general" | "documents" | "browser";

export function CommandCenterView({
  settings,
  initialInstruction,
  onTaskCreated,
  onOpenSettings,
}: {
  settings: NexusSettings | null;
  initialInstruction: string;
  onTaskCreated: (task: TaskRecord) => void;
  onOpenSettings: () => void;
}) {
  const [mode, setMode] = useState<ModeTab>("autonomous");
  const [maxSteps, setMaxSteps] = useState(8);
  const [instruction, setInstruction] = useState(
    initialInstruction || "List open desktop windows and inspect what's running"
  );
  const [browserUrl, setBrowserUrl] = useState("https://example.com");
  const [browserAction, setBrowserAction] = useState<"inspect" | "download">("inspect");
  const [rootPath, setRootPath] = useState(settings?.approved_roots[0] ?? "");
  const [autoApproveL2, setAutoApproveL2] = useState(false);
  const [useLlm, setUseLlm] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [previewing, setPreviewing] = useState(false);
  const [previewFiles, setPreviewFiles] = useState<Array<{ name: string; size: number; extension: string }> | null>(null);
  const [error, setError] = useState<string | null>(null);

  const effectiveRoot = rootPath || settings?.approved_roots[0] || "";

  async function handlePreview() {
    if (!effectiveRoot.trim()) {
      setError("Enter a target directory that is listed in Settings → Approved Roots.");
      return;
    }
    setError(null);
    setPreviewing(true);
    try {
      const res = await api.previewFiles({ directory: effectiveRoot.trim(), recursive: false });
      setPreviewFiles(res.files);
    } catch (err) {
      setPreviewFiles(null);
      setError(err instanceof Error ? err.message : "Failed to preview directory.");
    } finally {
      setPreviewing(false);
    }
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const finalInstruction =
      mode === "browser"
        ? browserAction === "download"
          ? `Download all PDFs from ${browserUrl.trim()}`
          : `Inspect webpage ${browserUrl.trim()}`
        : instruction.trim();

    if (!finalInstruction) {
      setError("Provide a task instruction.");
      return;
    }
    if (mode !== "browser" && !effectiveRoot.trim()) {
      setError("Provide a target directory inside your Approved Roots.");
      return;
    }
    if (mode === "browser" && browserAction === "download" && !effectiveRoot.trim()) {
      setError("Provide a destination directory inside your Approved Roots.");
      return;
    }

    setError(null);
    setSubmitting(true);
    try {
      const task =
        mode === "autonomous"
          ? await api.createAutonomousTask({
              goal: finalInstruction,
              root_path: effectiveRoot.trim(),
              auto_approve_l2: autoApproveL2,
              max_steps: maxSteps,
            })
          : await api.createTask({
              instruction: finalInstruction,
              root_path: effectiveRoot.trim() || "browser-session",
              auto_approve_l2: autoApproveL2,
              use_llm: useLlm,
            });
      onTaskCreated(task);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit task.");
    } finally {
      setSubmitting(false);
    }
  }

  const noRoots = !settings || settings.approved_roots.length === 0;

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <h1 className="text-3xl font-medium text-ink">Command Center</h1>
        <p className="text-sm text-ink-muted mt-1">
          Delegate file, document intelligence, or browser tasks. NEXUS plans, checks policy boundaries, executes deterministically, and verifies evidence.
        </p>
      </div>

      {noRoots && (
        <div className="nexus-card p-4 border-amber-200 bg-amber-50/70 flex items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <ShieldAlert className="w-5 h-5 text-warning mt-0.5 shrink-0" />
            <div>
              <p className="text-sm font-medium text-ink">No approved root directories configured</p>
              <p className="text-xs text-ink-muted mt-0.5">
                File and download operations only run inside explicitly approved folders.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onOpenSettings}
            className="px-3 py-1.5 rounded-lg bg-surface border border-line text-xs font-medium hover:bg-surface-muted shrink-0"
          >
            Configure Roots
          </button>
        </div>
      )}

      <div className="inline-flex flex-wrap p-1 rounded-xl bg-surface-muted border border-line gap-1">
        {(
          [
            { id: "autonomous", label: "Autonomous Agent Loop", icon: Sparkles },
            { id: "general", label: "Direct Plan", icon: Play },
            { id: "documents", label: "Documents", icon: FileText },
            { id: "browser", label: "Browser", icon: Globe },
          ] as const
        ).map((tab) => {
          const Icon = tab.icon;
          const active = mode === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setMode(tab.id)}
              className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-medium transition-colors ${
                active
                  ? "bg-surface text-ink shadow-sm border border-line/80"
                  : "text-ink-muted hover:text-ink"
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {tab.label}
            </button>
          );
        })}
      </div>

      <form onSubmit={handleSubmit} className="nexus-card p-6 space-y-5">
        {mode === "browser" ? (
          <div className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-[1fr_200px] gap-3">
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-ink-muted mb-2">
                  Target URL (http/https only)
                </label>
                <input
                  type="url"
                  value={browserUrl}
                  onChange={(e) => setBrowserUrl(e.target.value)}
                  placeholder="https://example.com"
                  className="w-full nexus-input px-3.5 py-2.5 text-sm font-mono"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-ink-muted mb-2">
                  Action
                </label>
                <select
                  value={browserAction}
                  onChange={(e) => setBrowserAction(e.target.value as "inspect" | "download")}
                  className="w-full nexus-input px-3 py-2.5 text-sm"
                >
                  <option value="inspect">Inspect page (L0)</option>
                  <option value="download">Download PDFs (L2)</option>
                </select>
              </div>
            </div>
            <p className="text-xs text-ink-muted">
              Uses Playwright with semantic locators and full-page screenshot evidence. Never bypasses CAPTCHA or authentication walls.
            </p>
          </div>
        ) : (
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-ink-muted mb-2">
              {mode === "documents" ? "Document Intelligence Action" : "Intended Outcome"}
            </label>
            <textarea
              rows={3}
              value={instruction}
              onChange={(e) => setInstruction(e.target.value)}
              placeholder="e.g., Extract tables from all PDFs to CSV and Excel"
              className="w-full nexus-input px-4 py-3 text-sm resize-none"
            />
            <div className="flex flex-wrap gap-2 mt-3">
              {(mode === "documents"
                ? [
                    "Extract and summarize all PDFs",
                    "Extract tables from all PDFs to CSV and Excel",
                    "Organize all PDFs by subject",
                  ]
                : [
                    "Organize all PDFs by subject",
                    "Find duplicate files",
                    "Extract and summarize all PDFs",
                    "Extract tables from all PDFs to CSV and Excel",
                    "Rename all files with prefix lecture",
                  ]
              ).map((sample) => (
                <button
                  key={sample}
                  type="button"
                  onClick={() => setInstruction(sample)}
                  className="text-xs px-3 py-1.5 rounded-full bg-surface-muted text-ink-muted hover:text-ink hover:bg-line/70 transition-colors"
                >
                  {sample}
                </button>
              ))}
            </div>
          </div>
        )}

        {(mode !== "browser" || browserAction === "download") && (
          <div className="grid grid-cols-1 md:grid-cols-[1fr_auto] gap-3 items-end">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-ink-muted mb-2">
                {mode === "browser" ? "Download Destination Directory" : "Target Directory (Approved Roots)"}
              </label>
              <input
                type="text"
                value={effectiveRoot}
                onChange={(e) => setRootPath(e.target.value)}
                placeholder="C:\Users\madha\Documents\Study"
                className="w-full nexus-input px-3.5 py-2.5 text-sm font-mono"
              />
            </div>
            <button
              type="button"
              onClick={handlePreview}
              disabled={previewing}
              className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg border border-line bg-surface hover:bg-surface-muted text-sm font-medium disabled:opacity-50"
            >
              <FolderSearch className="w-4 h-4" />
              {previewing ? "Scanning..." : "Preview Files"}
            </button>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-6 pt-1 text-sm text-ink-muted">
          <label className="inline-flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={autoApproveL2}
              onChange={(e) => setAutoApproveL2(e.target.checked)}
              className="rounded border-line accent-accent"
            />
            <span>Auto-approve L2 actions within approved root</span>
          </label>
          {mode === "autonomous" && (
            <label className="inline-flex items-center gap-2">
              <span>Max steps:</span>
              <input
                type="number"
                min={1}
                max={12}
                value={maxSteps}
                onChange={(e) => setMaxSteps(Number(e.target.value) || 8)}
                className="w-16 nexus-input px-2 py-1 text-xs font-mono"
              />
            </label>
          )}
          {mode === "general" && (
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={useLlm}
                onChange={(e) => setUseLlm(e.target.checked)}
                className="rounded border-line accent-accent"
              />
              <span>Use local Ollama for open-ended instructions</span>
            </label>
          )}
        </div>

        {error && (
          <div className="text-sm text-danger bg-red-50 border border-red-200 rounded-lg px-4 py-2.5">
            {error}
          </div>
        )}

        <div className="flex items-center justify-between pt-2 border-t border-line">
          <span className="text-xs text-ink-muted">
            L0–L1 run immediately. L2–L3 require explicit approval unless configured.
          </span>
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-accent hover:bg-accent-hover text-white text-sm font-medium transition-colors disabled:opacity-50"
          >
            <Play className="w-4 h-4" />
            {submitting ? "Planning..." : "Plan & Run Task"}
            <ArrowRight className="w-4 h-4" />
          </button>
        </div>
      </form>

      {previewFiles !== null && (
        <div className="nexus-card p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-lg font-medium text-ink">Directory Preview</h3>
            <span className="text-xs font-mono text-ink-muted">{previewFiles.length} file(s)</span>
          </div>
          {previewFiles.length === 0 ? (
            <p className="text-sm text-ink-muted">Directory is empty.</p>
          ) : (
            <div className="divide-y divide-line max-h-56 overflow-y-auto">
              {previewFiles.slice(0, 50).map((f) => (
                <div key={f.name} className="py-2 flex items-center justify-between text-sm">
                  <span className="font-mono text-xs text-ink truncate pr-4">{f.name}</span>
                  <span className="text-xs text-ink-muted shrink-0">{f.size} bytes</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
