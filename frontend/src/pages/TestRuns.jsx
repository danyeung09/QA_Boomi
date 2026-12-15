import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client.js";
import StatusBadge from "../components/StatusBadge.jsx";
import Table from "../components/Table.jsx";

export default function TestRuns() {
  const [runs, setRuns] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [error, setError] = useState("");
  const navigate = useNavigate();

  useEffect(() => {
    api
      .listRuns(statusFilter ? { status: statusFilter } : {})
      .then(setRuns)
      .catch((err) => setError(err.message));
  }, [statusFilter]);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold">Test Runs</h1>
          <p className="mt-1 text-sm" style={{ color: "var(--text-secondary)" }}>
            History of manual and scheduled regression runs.
          </p>
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-md border px-3 py-1.5 text-sm"
          style={{ borderColor: "var(--border)", background: "var(--surface-1)", color: "var(--text-primary)" }}
        >
          <option value="">All statuses</option>
          <option value="pass">Pass</option>
          <option value="fail">Fail</option>
          <option value="error">Error</option>
        </select>
      </div>

      {error && <p style={{ color: "var(--status-critical)" }}>{error}</p>}

      <Table
        columns={[
          { key: "id", header: "Run", render: (r) => `#${r.id}` },
          { key: "suite_id", header: "Suite", render: (r) => `Suite ${r.suite_id}` },
          { key: "trigger", header: "Trigger" },
          { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
          { key: "started_at", header: "Started", render: (r) => new Date(r.started_at).toLocaleString() },
          {
            key: "duration",
            header: "Duration",
            render: (r) =>
              r.finished_at
                ? `${Math.round((new Date(r.finished_at) - new Date(r.started_at)) / 1000)}s`
                : "—",
          },
        ]}
        rows={runs}
        onRowClick={(row) => navigate(`/test-runs/${row.id}`)}
        emptyMessage="No test runs recorded yet."
      />
    </div>
  );
}
