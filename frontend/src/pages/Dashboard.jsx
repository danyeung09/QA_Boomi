import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client.js";
import KpiTile from "../components/KpiTile.jsx";
import StatusBadge from "../components/StatusBadge.jsx";
import Table from "../components/Table.jsx";
import TrendChart from "../components/TrendChart.jsx";

export default function Dashboard() {
  const [summary, setSummary] = useState(null);
  const [trend, setTrend] = useState([]);
  const [recentRuns, setRecentRuns] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api.dashboardSummary(), api.dashboardTrend(14), api.listRuns({ limit: 8 })])
      .then(([s, t, runs]) => {
        setSummary(s);
        setTrend(t);
        setRecentRuns(runs);
      })
      .catch((err) => setError(err.message));
  }, []);

  if (error) return <p style={{ color: "var(--status-critical)" }}>{error}</p>;
  if (!summary) return <p style={{ color: "var(--text-muted)" }}>Loading…</p>;

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-xl font-semibold">Dashboard</h1>
        <p className="mt-1 text-sm" style={{ color: "var(--text-secondary)" }}>
          Execution monitoring and regression health at a glance.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <KpiTile label="Runs Today" value={summary.total_runs_today} />
        <KpiTile
          label="7-Day Pass Rate"
          value={`${summary.pass_rate_7d}%`}
          tone={summary.pass_rate_7d >= 90 ? "good" : summary.pass_rate_7d >= 70 ? "warning" : "critical"}
        />
        <KpiTile
          label="Failed Executions (24h)"
          value={summary.failed_executions_24h}
          tone={summary.failed_executions_24h > 0 ? "critical" : "good"}
        />
        <KpiTile label="Active Schedules" value={summary.active_schedules} />
      </div>

      <div className="rounded-lg border p-4" style={{ borderColor: "var(--border)", background: "var(--surface-1)" }}>
        <h2 className="mb-2 text-sm font-medium" style={{ color: "var(--text-secondary)" }}>
          Pass Rate — Last 14 Days
        </h2>
        <TrendChart data={trend} />
      </div>

      <div>
        <h2 className="mb-2 text-sm font-medium" style={{ color: "var(--text-secondary)" }}>
          Recent Test Runs
        </h2>
        <Table
          columns={[
            { key: "id", header: "Run", render: (r) => <Link to={`/test-runs/${r.id}`}>#{r.id}</Link> },
            { key: "suite_id", header: "Suite", render: (r) => `Suite ${r.suite_id}` },
            { key: "trigger", header: "Trigger" },
            { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
            { key: "started_at", header: "Started", render: (r) => new Date(r.started_at).toLocaleString() },
          ]}
          rows={recentRuns}
          emptyMessage="No test runs yet — go create and run a test suite."
        />
      </div>
    </div>
  );
}
