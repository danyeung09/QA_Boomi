import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client.js";
import StatusBadge from "../components/StatusBadge.jsx";

export default function TestRunDetail() {
  const { runId } = useParams();
  const [run, setRun] = useState(null);
  const [error, setError] = useState("");
  const [exportError, setExportError] = useState("");

  useEffect(() => {
    api.getRun(runId).then(setRun).catch((err) => setError(err.message));
  }, [runId]);

  if (error) return <p style={{ color: "var(--status-critical)" }}>{error}</p>;
  if (!run) return <p style={{ color: "var(--text-muted)" }}>Loading…</p>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <Link to="/test-runs" className="text-sm" style={{ color: "var(--text-secondary)" }}>
            ← Test Runs
          </Link>
          <div className="mt-1 flex items-center gap-3">
            <h1 className="text-xl font-semibold">Run #{run.id}</h1>
            <StatusBadge status={run.status} />
          </div>
          <p className="mt-1 text-sm" style={{ color: "var(--text-secondary)" }}>
            Suite {run.suite_id} · {run.trigger} · started {new Date(run.started_at).toLocaleString()}
          </p>
        </div>
        <button
          onClick={() => {
            setExportError("");
            api.downloadRunCsv(run.id).catch((err) => setExportError(err.message));
          }}
          className="rounded-md border px-3 py-1.5 text-sm"
          style={{ borderColor: "var(--border)" }}
        >
          Export CSV
        </button>
      </div>
      {exportError && <p style={{ color: "var(--status-critical)" }}>{exportError}</p>}

      <div className="overflow-x-auto rounded-lg border" style={{ borderColor: "var(--border)" }}>
        <table className="w-full text-sm">
          <thead>
            <tr style={{ borderBottom: "1px solid var(--border)" }}>
              {["Case", "Status", "Response Code", "Time", "Error"].map((h) => (
                <th key={h} className="px-4 py-2 text-left text-xs font-medium uppercase tracking-wide" style={{ color: "var(--text-muted)" }}>
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {run.results.map((r) => (
              <tr key={r.id} style={{ borderBottom: "1px solid var(--border)" }}>
                <td className="px-4 py-2">{r.case_name}</td>
                <td className="px-4 py-2">
                  <StatusBadge status={r.status} />
                </td>
                <td className="px-4 py-2" style={{ fontVariantNumeric: "tabular-nums" }}>
                  {r.response_code ?? "—"}
                </td>
                <td className="px-4 py-2" style={{ fontVariantNumeric: "tabular-nums" }}>
                  {r.response_time_ms ? `${r.response_time_ms}ms` : "—"}
                </td>
                <td className="px-4 py-2" style={{ color: "var(--status-critical)" }}>
                  {r.error_message}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
