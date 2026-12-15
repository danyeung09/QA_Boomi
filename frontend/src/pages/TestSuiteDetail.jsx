import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client.js";
import StatusBadge from "../components/StatusBadge.jsx";

const EMPTY_CASE = {
  name: "",
  method: "GET",
  url_template: "",
  headers_json: "{}",
  body_json: "",
  assertions_json: '[{"type": "status_code", "value": 200}]',
};

export default function TestSuiteDetail() {
  const { suiteId } = useParams();
  const [suite, setSuite] = useState(null);
  const [form, setForm] = useState(EMPTY_CASE);
  const [error, setError] = useState("");
  const [running, setRunning] = useState(false);
  const [lastRun, setLastRun] = useState(null);

  const refresh = () => api.getSuite(suiteId).then(setSuite).catch((err) => setError(err.message));

  useEffect(() => {
    refresh();
  }, [suiteId]);

  const handleAddCase = async (e) => {
    e.preventDefault();
    setError("");
    try {
      JSON.parse(form.headers_json || "{}");
      JSON.parse(form.assertions_json || "[]");
      if (form.body_json) JSON.parse(form.body_json);
    } catch {
      setError("Headers, body, and assertions must be valid JSON.");
      return;
    }
    try {
      await api.createTestCase(suiteId, { ...form, order: (suite?.test_cases.length ?? 0) + 1 });
      setForm(EMPTY_CASE);
      refresh();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDeleteCase = async (caseId) => {
    if (!confirm("Delete this test case? Its results in past runs are kept.")) return;
    setError("");
    try {
      await api.deleteTestCase(suiteId, caseId);
      refresh();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleRun = async () => {
    setRunning(true);
    setError("");
    try {
      const run = await api.runSuite(suiteId);
      setLastRun(run);
    } catch (err) {
      setError(err.message);
    } finally {
      setRunning(false);
    }
  };

  if (!suite) return <p style={{ color: "var(--text-muted)" }}>Loading…</p>;

  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <Link to="/test-suites" className="text-sm" style={{ color: "var(--text-secondary)" }}>
            ← Test Suites
          </Link>
          <h1 className="text-xl font-semibold">{suite.name}</h1>
          <p className="mt-1 text-sm" style={{ color: "var(--text-secondary)" }}>
            {suite.description}
          </p>
        </div>
        <button
          onClick={handleRun}
          disabled={running || !suite.test_cases.length}
          className="rounded-md px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
          style={{ background: "var(--series-1)" }}
        >
          {running ? "Running…" : "Run Now"}
        </button>
      </div>

      {error && <p style={{ color: "var(--status-critical)" }}>{error}</p>}

      {lastRun && (
        <div className="rounded-lg border p-4" style={{ borderColor: "var(--border)", background: "var(--surface-1)" }}>
          <div className="mb-3 flex items-center gap-3">
            <h2 className="text-sm font-medium" style={{ color: "var(--text-secondary)" }}>
              Last Run Result
            </h2>
            <StatusBadge status={lastRun.status} />
            <Link to={`/test-runs/${lastRun.id}`} className="text-xs" style={{ color: "var(--series-1)" }}>
              View full run →
            </Link>
          </div>
          <ul className="space-y-2 text-sm">
            {lastRun.results.map((r) => (
              <li key={r.id} className="flex items-center justify-between border-t pt-2" style={{ borderColor: "var(--border)" }}>
                <span>{r.case_name}</span>
                <div className="flex items-center gap-3">
                  <span style={{ color: "var(--text-muted)" }}>
                    {r.response_time_ms === null ? "—" : `${r.response_time_ms}ms`}
                  </span>
                  <StatusBadge status={r.status} />
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div>
        <h2 className="mb-2 text-sm font-medium" style={{ color: "var(--text-secondary)" }}>
          Test Cases
        </h2>
        {suite.test_cases.length === 0 ? (
          <p className="text-sm" style={{ color: "var(--text-muted)" }}>
            No test cases yet — add one below.
          </p>
        ) : (
          <ul className="space-y-2">
            {suite.test_cases.map((c) => (
              <li
                key={c.id}
                className="flex items-center justify-between rounded-lg border p-3 text-sm"
                style={{ borderColor: "var(--border)", background: "var(--surface-1)" }}
              >
                <div>
                  <span className="mr-2 rounded px-1.5 py-0.5 text-xs font-medium" style={{ background: "var(--page-plane)", color: "var(--text-secondary)" }}>
                    {c.method}
                  </span>
                  <span className="font-medium">{c.name}</span>
                  <div className="mt-1 font-mono text-xs" style={{ color: "var(--text-muted)" }}>
                    {c.url_template}
                  </div>
                </div>
                <button onClick={() => handleDeleteCase(c.id)} className="text-xs" style={{ color: "var(--status-critical)" }}>
                  Delete
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      <form
        onSubmit={handleAddCase}
        className="grid grid-cols-1 gap-3 rounded-lg border p-4 sm:grid-cols-2"
        style={{ borderColor: "var(--border)", background: "var(--surface-1)" }}
      >
        <h3 className="text-sm font-medium sm:col-span-2" style={{ color: "var(--text-secondary)" }}>
          Add Test Case
        </h3>
        <Field label="Name" value={form.name} onChange={(v) => setForm({ ...form, name: v })} required />
        <label className="block text-sm">
          <span style={{ color: "var(--text-secondary)" }}>Method</span>
          <select
            value={form.method}
            onChange={(e) => setForm({ ...form, method: e.target.value })}
            className="mt-1 w-full rounded-md border px-3 py-1.5 text-sm"
            style={{ borderColor: "var(--border)", background: "var(--page-plane)", color: "var(--text-primary)" }}
          >
            {["GET", "POST", "PUT", "PATCH", "DELETE"].map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        </label>
        <Field
          label="URL"
          value={form.url_template}
          onChange={(v) => setForm({ ...form, url_template: v })}
          className="sm:col-span-2"
          placeholder="https://your-boomi-api.example.com/ws/rest/..."
          required
        />
        <Field label="Headers (JSON)" value={form.headers_json} onChange={(v) => setForm({ ...form, headers_json: v })} mono />
        <Field label="Body (JSON, optional)" value={form.body_json} onChange={(v) => setForm({ ...form, body_json: v })} mono />
        <Field
          label="Assertions (JSON array)"
          value={form.assertions_json}
          onChange={(v) => setForm({ ...form, assertions_json: v })}
          className="sm:col-span-2"
          mono
        />
        <p className="text-xs sm:col-span-2" style={{ color: "var(--text-muted)" }}>
          Assertion types: <code>status_code</code>, <code>json_path</code> (with <code>path</code> + <code>value</code>),{" "}
          <code>contains</code>, <code>max_response_ms</code>.
        </p>
        <div className="sm:col-span-2">
          <button type="submit" className="rounded-md px-4 py-2 text-sm font-medium text-white" style={{ background: "var(--series-1)" }}>
            Add Test Case
          </button>
        </div>
      </form>
    </div>
  );
}

function Field({ label, value, onChange, className = "", mono = false, ...rest }) {
  return (
    <label className={`block text-sm ${className}`}>
      <span style={{ color: "var(--text-secondary)" }}>{label}</span>
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className={`mt-1 w-full rounded-md border px-3 py-1.5 text-sm ${mono ? "font-mono" : ""}`}
        style={{ borderColor: "var(--border)", background: "var(--page-plane)", color: "var(--text-primary)" }}
        {...rest}
      />
    </label>
  );
}
