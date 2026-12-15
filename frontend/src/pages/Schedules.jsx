import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import Table from "../components/Table.jsx";

export default function Schedules() {
  const [schedules, setSchedules] = useState([]);
  const [suites, setSuites] = useState([]);
  const [suiteId, setSuiteId] = useState("");
  const [cron, setCron] = useState("0 */6 * * *");
  const [error, setError] = useState("");

  const refresh = () => api.listSchedules().then(setSchedules).catch((err) => setError(err.message));

  useEffect(() => {
    refresh();
    api.listSuites().then(setSuites);
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.createSchedule({ suite_id: Number(suiteId), cron_expression: cron, enabled: true });
      setSuiteId("");
      setCron("0 */6 * * *");
      refresh();
    } catch (err) {
      setError(err.message);
    }
  };

  const toggleEnabled = async (schedule) => {
    await api.updateSchedule(schedule.id, { enabled: !schedule.enabled });
    refresh();
  };

  const handleDelete = async (id) => {
    if (!confirm("Delete this schedule?")) return;
    await api.deleteSchedule(id);
    refresh();
  };

  const suiteName = (id) => suites.find((s) => s.id === id)?.name ?? `Suite ${id}`;

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-xl font-semibold">Schedules</h1>
        <p className="mt-1 text-sm" style={{ color: "var(--text-secondary)" }}>
          Cron-based regression runs for your test suites (standard 5-field crontab syntax).
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="grid grid-cols-1 gap-3 rounded-lg border p-4 sm:grid-cols-3"
        style={{ borderColor: "var(--border)", background: "var(--surface-1)" }}
      >
        <label className="block text-sm">
          <span style={{ color: "var(--text-secondary)" }}>Suite</span>
          <select
            value={suiteId}
            onChange={(e) => setSuiteId(e.target.value)}
            required
            className="mt-1 w-full rounded-md border px-3 py-1.5 text-sm"
            style={{ borderColor: "var(--border)", background: "var(--page-plane)", color: "var(--text-primary)" }}
          >
            <option value="" disabled>
              Select a suite
            </option>
            {suites.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm sm:col-span-2">
          <span style={{ color: "var(--text-secondary)" }}>Cron Expression</span>
          <input
            value={cron}
            onChange={(e) => setCron(e.target.value)}
            required
            className="mt-1 w-full rounded-md border px-3 py-1.5 text-sm font-mono"
            style={{ borderColor: "var(--border)", background: "var(--page-plane)", color: "var(--text-primary)" }}
          />
        </label>
        {error && (
          <p className="sm:col-span-3 text-sm" style={{ color: "var(--status-critical)" }}>
            {error}
          </p>
        )}
        <div className="sm:col-span-3">
          <button
            type="submit"
            className="rounded-md px-4 py-2 text-sm font-medium text-white"
            style={{ background: "var(--series-1)" }}
          >
            Create Schedule
          </button>
        </div>
      </form>

      <Table
        columns={[
          { key: "suite_id", header: "Suite", render: (r) => suiteName(r.suite_id) },
          { key: "cron_expression", header: "Cron" },
          {
            key: "enabled",
            header: "Enabled",
            render: (r) => (
              <button onClick={() => toggleEnabled(r)} className="text-xs" style={{ color: r.enabled ? "var(--status-good)" : "var(--text-muted)" }}>
                {r.enabled ? "Enabled" : "Disabled"}
              </button>
            ),
          },
          { key: "last_run_at", header: "Last Run", render: (r) => (r.last_run_at ? new Date(r.last_run_at).toLocaleString() : "—") },
          { key: "next_run_at", header: "Next Run", render: (r) => (r.next_run_at ? new Date(r.next_run_at).toLocaleString() : "—") },
          {
            key: "actions",
            header: "",
            render: (r) => (
              <button onClick={() => handleDelete(r.id)} className="text-xs" style={{ color: "var(--status-critical)" }}>
                Delete
              </button>
            ),
          },
        ]}
        rows={schedules}
        emptyMessage="No schedules configured yet."
      />
    </div>
  );
}
