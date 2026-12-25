import { useEffect, useState } from "react";
import { Search } from "lucide-react";
import type { AppView } from "../types";

interface PaletteItem {
  id: string;
  label: string;
  hint: string;
  action: () => void;
}

export function CommandPalette({
  open,
  onClose,
  onNavigate,
  onQuickPrompt,
}: {
  open: boolean;
  onClose: () => void;
  onNavigate: (view: AppView) => void;
  onQuickPrompt: (instruction: string) => void;
}) {
  const [query, setQuery] = useState("");

  useEffect(() => {
    if (!open) setQuery("");
  }, [open]);

  if (!open) return null;

  const items: PaletteItem[] = [
    { id: "nav-dash", label: "Dashboard", hint: "Overview & recent tasks", action: () => onNavigate("dashboard") },
    { id: "nav-cmd", label: "Command Center", hint: "Delegate a new task", action: () => onNavigate("command") },
    { id: "nav-exec", label: "Execution Workspace", hint: "Inspect steps & evidence", action: () => onNavigate("execution") },
    { id: "nav-app", label: "Approval Center", hint: "Review pending L2–L4 actions", action: () => onNavigate("approvals") },
    { id: "nav-wf", label: "Workflow Library", hint: "Saved reusable automations", action: () => onNavigate("workflows") },
    { id: "nav-cap", label: "Capabilities & AI", hint: "Registry & Ollama status", action: () => onNavigate("capabilities") },
    { id: "nav-hist", label: "Task History", hint: "Audit trail of all tasks", action: () => onNavigate("history") },
    { id: "nav-set", label: "Settings", hint: "Approved roots & privacy", action: () => onNavigate("settings") },
    {
      id: "act-org",
      label: "Organize PDFs by subject",
      hint: "Quick command",
      action: () => onQuickPrompt("Organize all PDFs by subject"),
    },
    {
      id: "act-dup",
      label: "Find duplicate files",
      hint: "Read-only SHA-256 scan",
      action: () => onQuickPrompt("Find duplicate files"),
    },
    {
      id: "act-sum",
      label: "Extract PDF summary & metadata",
      hint: "Phase 4 Document Intelligence",
      action: () => onQuickPrompt("Extract and summarize all PDFs"),
    },
    {
      id: "act-tbl",
      label: "Extract PDF tables to CSV & Excel",
      hint: "Phase 4 Document Intelligence",
      action: () => onQuickPrompt("Extract tables from all PDFs to CSV and Excel"),
    },
    {
      id: "act-ren",
      label: "Bulk rename files with prefix doc",
      hint: "Quick command",
      action: () => onQuickPrompt("Rename all files with prefix doc"),
    },
    {
      id: "act-brw",
      label: "Inspect webpage with Playwright",
      hint: "Phase 5 Browser Automation",
      action: () => onQuickPrompt("Inspect webpage https://example.com"),
    },
  ].filter(
    (item) =>
      item.label.toLowerCase().includes(query.toLowerCase()) ||
      item.hint.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <div
      className="fixed inset-0 z-50 bg-stone-900/30 backdrop-blur-[2px] flex items-start justify-center pt-24 px-4"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Command palette"
    >
      <div
        className="w-full max-w-xl nexus-card shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-3 px-4 py-3.5 border-b border-line">
          <Search className="w-4 h-4 text-ink-muted shrink-0" />
          <input
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Jump to view or launch a quick automation..."
            className="w-full bg-transparent text-sm text-ink placeholder:text-ink-muted focus:outline-none"
          />
          <kbd className="text-[11px] font-mono px-1.5 py-0.5 rounded border border-line text-ink-muted">
            ESC
          </kbd>
        </div>
        <div className="max-h-80 overflow-y-auto p-2">
          {items.length === 0 ? (
            <p className="text-sm text-ink-muted text-center py-8">No matching commands.</p>
          ) : (
            items.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  item.action();
                  onClose();
                }}
                className="w-full flex items-center justify-between px-3 py-2.5 rounded-lg text-left hover:bg-surface-muted transition-colors"
              >
                <span className="text-sm font-medium text-ink">{item.label}</span>
                <span className="text-xs text-ink-muted">{item.hint}</span>
              </button>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
