import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import Table from "../components/Table.jsx";

const EMPTY_FORM = { name: "", account_id: "", username: "", token: "", base_url: "https://api.boomi.com/api/rest/v1" };

export default function Environments() {
  const [environments, setEnvironments] = useState([]);
  const [form, setForm] = useState(EMPTY_FORM);
  const [error, setError] = useState("");
  const [testResults, setTestResults] = useState({});

  const refresh = () => api.listEnvironments().then(setEnvironments).catch((err) => setError(err.message));

  useEffect(() => {
    refresh();
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.createEnvironment(form);
      setForm(EMPTY_FORM);
      refresh();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleTestConnection = async (id) => {
    setTestResults((prev) => ({ ...prev, [id]: { loading: true } }));
    try {
      const result = await api.testConnection(id);
      setTestResults((prev) => ({ ...prev, [id]: result }));
    } catch (err) {
      setTestResults((prev) => ({ ...prev, [id]: { success: false, message: err.message } }));
    }
  };

  const handleDelete = async (id) => {
    if (
      !confirm(
        "Delete this environment and its synced execution records? Linked test suites are kept, but lose their environment reference."
      )
    )
      return;
    setError("");
    try {
      await api.deleteEnvironment(id);
      refresh();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-xl font-semibold">Environments</h1>
        <p className="mt-1 text-sm" style={{ color: "var(--text-secondary)" }}>
          Boomi AtomSphere connections. Credentials are encrypted at rest and never redisplayed.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-3 rounded-lg border p-4 sm:grid-cols-2" style={{ borderColor: "var(--border)", background: "var(--surface-1)" }}>
        <Field label="Name" value={form.name} onChange={(v) => setForm({ ...form, name: v })} placeholder="Test / Production" required />
        <Field label="Account ID" value={form.account_id} onChange={(v) => setForm({ ...form, account_id: v })} required />
        <Field label="Username" value={form.username} onChange={(v) => setForm({ ...form, username: v })} placeholder="user@company.com or BOOMI_TOKEN.user" />
        <Field label="Token / Password" value={form.token} onChange={(v) => setForm({ ...form, token: v })} type="password" />
        <Field label="Base URL" value={form.base_url} onChange={(v) => setForm({ ...form, base_url: v })} className="sm:col-span-2" />
        {error && <p className="sm:col-span-2 text-sm" style={{ color: "var(--status-critical)" }}>{error}</p>}
        <div className="sm:col-span-2">
          <button type="submit" className="rounded-md px-4 py-2 text-sm font-medium text-white" style={{ background: "var(--series-1)" }}>
            Add Environment
          </button>
        </div>
      </form>

      <Table
        columns={[
          { key: "name", header: "Name" },
          { key: "account_id", header: "Account ID" },
          { key: "username", header: "Username" },
          { key: "base_url", header: "Base URL" },
          {
            key: "actions",
            header: "Actions",
            render: (row) => (
              <div className="flex items-center gap-2">
                <button
                  onClick={() => handleTestConnection(row.id)}
                  className="rounded-md border px-2 py-1 text-xs"
                  style={{ borderColor: "var(--border)" }}
                >
                  Test Connection
                </button>
                <button onClick={() => handleDelete(row.id)} className="text-xs" style={{ color: "var(--status-critical)" }}>
                  Delete
                </button>
                {testResults[row.id] && !testResults[row.id].loading && (
                  <span
                    className="text-xs"
                    style={{ color: testResults[row.id].success ? "var(--status-good)" : "var(--status-critical)" }}
                  >
                    {testResults[row.id].message}
                  </span>
                )}
                {testResults[row.id]?.loading && <span className="text-xs" style={{ color: "var(--text-muted)" }}>Testing…</span>}
              </div>
            ),
          },
        ]}
        rows={environments}
        emptyMessage="No environments configured yet."
      />
    </div>
  );
}

function Field({ label, value, onChange, type = "text", className = "", ...rest }) {
  return (
    <label className={`block text-sm ${className}`}>
      <span style={{ color: "var(--text-secondary)" }}>{label}</span>
      <input
        type={type}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="mt-1 w-full rounded-md border px-3 py-1.5 text-sm"
        style={{ borderColor: "var(--border)", background: "var(--page-plane)", color: "var(--text-primary)" }}
        {...rest}
      />
    </label>
  );
}
