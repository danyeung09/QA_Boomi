import { useEffect, useRef, useState } from "react";
import { api } from "../api/client.js";
import Table from "../components/Table.jsx";

const PAGE_SIZE = 100;

export default function Executions() {
  const [executions, setExecutions] = useState([]);
  const [environments, setEnvironments] = useState([]);
  const [environmentId, setEnvironmentId] = useState("");
  const [syncing, setSyncing] = useState(false);
  const [syncMessage, setSyncMessage] = useState("");
  const [error, setError] = useState("");
  const [hasMore, setHasMore] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const latestRequest = useRef(0);

  const load = async (offset) => {
    // Ignore responses overtaken by a newer request (e.g. the environment changed).
    const requestId = ++latestRequest.current;
    setLoadingMore(offset > 0);
    setError("");
    try {
      const params = { limit: PAGE_SIZE, offset };
      if (environmentId) params.environment_id = environmentId;
      const page = await api.listExecutions(params);
      if (requestId !== latestRequest.current) return;
      setExecutions((prev) => (offset ? [...prev, ...page] : page));
      setHasMore(page.length === PAGE_SIZE);
    } catch (err) {
      if (requestId === latestRequest.current) setError(err.message);
    } finally {
      if (requestId === latestRequest.current) setLoadingMore(false);
    }
  };

  const refresh = () => load(0);

  useEffect(() => {
    refresh();
  }, [environmentId]);

  useEffect(() => {
    api.listEnvironments().then(setEnvironments);
  }, []);

  const handleSync = async () => {
    if (!environmentId) {
      setSyncMessage("Select an environment first.");
      return;
    }
    setSyncing(true);
    setSyncMessage("");
    try {
      const result = await api.syncExecutions(environmentId);
      setSyncMessage(result.message);
      if (result.success) refresh();
    } catch (err) {
      setSyncMessage(err.message);
    } finally {
      setSyncing(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold">Executions</h1>
          <p className="mt-1 text-sm" style={{ color: "var(--text-secondary)" }}>
            Boomi process execution records, synced from AtomSphere on demand.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={environmentId}
            onChange={(e) => setEnvironmentId(e.target.value)}
            className="rounded-md border px-3 py-1.5 text-sm"
            style={{ borderColor: "var(--border)", background: "var(--surface-1)", color: "var(--text-primary)" }}
          >
            <option value="">All environments</option>
            {environments.map((env) => (
              <option key={env.id} value={env.id}>
                {env.name}
              </option>
            ))}
          </select>
          <button
            onClick={handleSync}
            disabled={syncing}
            className="rounded-md px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
            style={{ background: "var(--series-1)" }}
          >
            {syncing ? "Syncing…" : "Sync Now"}
          </button>
        </div>
      </div>

      {syncMessage && <p style={{ color: "var(--text-secondary)" }}>{syncMessage}</p>}
      {error && <p style={{ color: "var(--status-critical)" }}>{error}</p>}

      <Table
        columns={[
          { key: "process_name", header: "Process", render: (r) => r.process_name || "—" },
          { key: "atom_name", header: "Atom", render: (r) => r.atom_name || "—" },
          { key: "status", header: "Status" },
          { key: "started_at", header: "Started", render: (r) => (r.started_at ? new Date(r.started_at).toLocaleString() : "—") },
          { key: "error_message", header: "Error", render: (r) => r.error_message || "—" },
        ]}
        rows={executions}
        emptyMessage="No execution records synced yet. Configure a real Boomi environment above and click Sync Now."
      />

      {hasMore && (
        <button
          onClick={() => load(executions.length)}
          disabled={loadingMore}
          className="rounded-md border px-4 py-2 text-sm disabled:opacity-50"
          style={{ borderColor: "var(--border)" }}
        >
          {loadingMore ? "Loading…" : "Load more"}
        </button>
      )}
    </div>
  );
}
