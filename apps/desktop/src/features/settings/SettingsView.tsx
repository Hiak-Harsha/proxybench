import { FormEvent, useCallback, useEffect, useState } from "react";
import { Download, KeyRound, Plus, Save, ShieldCheck, Trash2 } from "lucide-react";
import { api } from "../../services/api";
import type { NexusSettings } from "../../types";

export function SettingsView({
  settings,
  onSaved,
}: {
  settings: NexusSettings | null;
  onSaved: (next: NexusSettings) => void;
}) {
  const [roots, setRoots] = useState<string[]>(settings?.approved_roots ?? []);
  const [newRoot, setNewRoot] = useState("");
  const [allowCloud, setAllowCloud] = useState(settings?.allow_cloud_ai ?? false);
  const [ollamaModel, setOllamaModel] = useState(settings?.ollama_model ?? "llama3.2:latest");
  const [ollamaUrl, setOllamaUrl] = useState(settings?.ollama_base_url ?? "http://127.0.0.1:11434");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [vaultBackend, setVaultBackend] = useState<string>("unknown");
  const [credentialRefs, setCredentialRefs] = useState<string[]>([]);
  const [refName, setRefName] = useState("");
  const [secretValue, setSecretValue] = useState("");
  const [vaultNotice, setVaultNotice] = useState<string | null>(null);
  const [vaultError, setVaultError] = useState<string | null>(null);

  useEffect(() => {
    if (settings) {
      setRoots(settings.approved_roots);
      setAllowCloud(settings.allow_cloud_ai);
      setOllamaModel(settings.ollama_model);
      setOllamaUrl(settings.ollama_base_url);
    }
  }, [settings]);

  const loadCredentials = useCallback(async () => {
    try {
      const res = await api.credentials();
      setVaultBackend(res.backend);
      setCredentialRefs(res.references);
    } catch (err) {
      setVaultError(err instanceof Error ? err.message : "Could not load credential vault.");
    }
  }, []);

  useEffect(() => {
    void loadCredentials();
  }, [loadCredentials]);

  function addRoot() {
    const cleaned = newRoot.trim();
    if (!cleaned || roots.includes(cleaned)) return;
    setRoots([...roots, cleaned]);
    setNewRoot("");
  }

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    setMessage(null);
    setError(null);
    setSaving(true);
    try {
      const updated = await api.updateSettings({
        approved_roots: roots,
        allow_cloud_ai: allowCloud,
        ollama_model: ollamaModel.trim(),
        ollama_base_url: ollamaUrl.trim(),
      });
      onSaved(updated);
      setMessage("Settings persisted to local SQLite store.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save settings.");
    } finally {
      setSaving(false);
    }
  }

  async function handleStoreCredential() {
    if (!refName.trim() || !secretValue) return;
    setVaultError(null);
    setVaultNotice(null);
    try {
      await api.storeCredential({ ref_name: refName.trim(), secret_value: secretValue });
      setVaultNotice(`Stored encrypted reference “${refName.trim()}”.`);
      setRefName("");
      setSecretValue("");
      await loadCredentials();
    } catch (err) {
      setVaultError(err instanceof Error ? err.message : "Failed to store credential.");
    }
  }

  async function handleDeleteCredential(name: string) {
    setVaultError(null);
    setVaultNotice(null);
    try {
      await api.deleteCredential(name);
      setVaultNotice(`Removed “${name}”.`);
      await loadCredentials();
    } catch (err) {
      setVaultError(err instanceof Error ? err.message : "Failed to delete credential.");
    }
  }

  async function handleExportAudit() {
    setVaultError(null);
    try {
      const res = await fetch(api.auditExportUrl());
      if (!res.ok) throw new Error(`Audit export failed (${res.status})`);
      const data = await res.json();
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `proxybench-audit-${new Date().toISOString().slice(0, 10)}.json`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      setVaultNotice("Redacted audit log exported.");
    } catch (err) {
      setVaultError(err instanceof Error ? err.message : "Failed to export audit log.");
    }
  }

  return (
    <div className="max-w-3xl space-y-6">
      <form onSubmit={handleSave} className="space-y-6">
        <div>
          <h1 className="text-3xl font-medium text-ink">Settings & Security</h1>
          <p className="text-sm text-ink-muted mt-1">
            Configure least-privilege filesystem boundaries, local-first AI provider routing, encrypted credentials, and audit exports.
          </p>
        </div>

        <div className="nexus-card p-6 space-y-4">
          <h2 className="text-xl font-medium text-ink">Approved Root Directories</h2>
          <p className="text-xs text-ink-muted">
            NEXUS refuses any filesystem read, scan, move, or rename outside these directories.
          </p>
          <div className="flex gap-2">
            <input
              value={newRoot}
              onChange={(e) => setNewRoot(e.target.value)}
              placeholder="C:\Users\madha\Documents\NEXUS_Sandbox"
              className="flex-1 nexus-input px-3.5 py-2 text-sm font-mono"
            />
            <button
              type="button"
              onClick={addRoot}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-line bg-surface hover:bg-surface-muted text-sm font-medium"
            >
              <Plus className="w-4 h-4" />
              Add
            </button>
          </div>
          {roots.length === 0 ? (
            <p className="text-xs text-ink-muted italic">No approved roots configured.</p>
          ) : (
            <div className="divide-y divide-line border border-line rounded-lg overflow-hidden">
              {roots.map((r) => (
                <div key={r} className="px-3.5 py-2.5 flex items-center justify-between bg-surface">
                  <span className="font-mono text-xs text-ink truncate pr-4">{r}</span>
                  <button
                    type="button"
                    onClick={() => setRoots(roots.filter((item) => item !== r))}
                    className="text-ink-muted hover:text-danger p-1"
                    aria-label={`Remove ${r}`}
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="nexus-card p-6 space-y-4">
          <h2 className="text-xl font-medium text-ink">AI Gateway & Privacy</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-ink-muted mb-1">Ollama Base URL</label>
              <input
                value={ollamaUrl}
                onChange={(e) => setOllamaUrl(e.target.value)}
                className="w-full nexus-input px-3 py-2 text-sm font-mono"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-ink-muted mb-1">Default Local Model</label>
              <input
                value={ollamaModel}
                onChange={(e) => setOllamaModel(e.target.value)}
                className="w-full nexus-input px-3 py-2 text-sm font-mono"
              />
            </div>
          </div>
          <label className="inline-flex items-center gap-2.5 text-sm text-ink cursor-pointer pt-1">
            <input
              type="checkbox"
              checked={allowCloud}
              onChange={(e) => setAllowCloud(e.target.checked)}
              className="rounded border-line accent-accent"
            />
            <span>Allow optional cloud AI routing (off by default — local-only enforced)</span>
          </label>
        </div>

        {error && (
          <div className="text-sm text-danger bg-red-50 border border-red-200 rounded-lg px-4 py-2.5">
            {error}
          </div>
        )}
        {message && (
          <div className="text-sm text-success bg-emerald-50 border border-emerald-200 rounded-lg px-4 py-2.5">
            {message}
          </div>
        )}

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-accent hover:bg-accent-hover text-white text-sm font-medium disabled:opacity-50"
          >
            <Save className="w-4 h-4" />
            {saving ? "Saving..." : "Save Settings"}
          </button>
        </div>
      </form>

      {/* DPAPI Credential Vault */}
      <div className="nexus-card p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <KeyRound className="w-4 h-4 text-accent" />
            <h2 className="text-xl font-medium text-ink">Credential Vault</h2>
          </div>
          <span className="nexus-tag font-mono text-[11px]">{vaultBackend}</span>
        </div>
        <p className="text-xs text-ink-muted">
          Secrets are encrypted locally via Windows DPAPI and are never returned to the UI, logs, or LLM prompts.
        </p>

        <div className="grid grid-cols-1 md:grid-cols-[1fr_1.4fr_auto] gap-2">
          <input
            value={refName}
            onChange={(e) => setRefName(e.target.value)}
            placeholder="ref name (e.g. github_token)"
            className="nexus-input px-3 py-2 text-sm font-mono"
          />
          <input
            type="password"
            value={secretValue}
            onChange={(e) => setSecretValue(e.target.value)}
            placeholder="Secret value (write-only)"
            className="nexus-input px-3 py-2 text-sm"
          />
          <button
            type="button"
            disabled={!refName.trim() || !secretValue}
            onClick={() => void handleStoreCredential()}
            className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg border border-line bg-surface hover:bg-surface-muted text-sm font-medium disabled:opacity-40"
          >
            <Plus className="w-4 h-4" />
            Store
          </button>
        </div>

        {credentialRefs.length === 0 ? (
          <p className="text-xs text-ink-muted italic">No credential references stored yet.</p>
        ) : (
          <div className="divide-y divide-line border border-line rounded-lg overflow-hidden">
            {credentialRefs.map((ref) => (
              <div key={ref} className="px-3.5 py-2.5 flex items-center justify-between bg-surface">
                <span className="font-mono text-xs text-ink">{ref}</span>
                <button
                  type="button"
                  onClick={() => void handleDeleteCredential(ref)}
                  className="text-ink-muted hover:text-danger p-1"
                  aria-label={`Delete credential ${ref}`}
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Audit Export */}
      <div className="nexus-card p-6 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-accent" />
            <h2 className="text-xl font-medium text-ink">Audit Trail Export</h2>
          </div>
          <p className="text-xs text-ink-muted">
            Download a secret-redacted JSON snapshot of recent tasks, risk classifications, and approval decisions.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void handleExportAudit()}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-line bg-surface hover:bg-surface-muted text-sm font-medium"
        >
          <Download className="w-4 h-4" />
          Export Audit JSON
        </button>
      </div>

      {vaultError && (
        <div className="text-sm text-danger bg-red-50 border border-red-200 rounded-lg px-4 py-2.5">
          {vaultError}
        </div>
      )}
      {vaultNotice && (
        <div className="text-sm text-success bg-emerald-50 border border-emerald-200 rounded-lg px-4 py-2.5">
          {vaultNotice}
        </div>
      )}
    </div>
  );
}
