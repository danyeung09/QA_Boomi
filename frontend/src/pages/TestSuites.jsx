import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client.js";
import Table from "../components/Table.jsx";

export default function TestSuites() {
  const [suites, setSuites] = useState([]);
  const [environments, setEnvironments] = useState([]);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [environmentId, setEnvironmentId] = useState("");
  const [error, setError] = useState("");
  const navigate = useNavigate();

  const refresh = () => api.listSuites().then(setSuites).catch((err) => setError(err.message));

  useEffect(() => {
    refresh();
    api.listEnvironments().then(setEnvironments);
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.createSuite({
        name,
        description,
        environment_id: environmentId ? Number(environmentId) : null,
      });
      setName("");
      setDescription("");
      setEnvironmentId("");
      refresh();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-xl font-semibold">Test Suites</h1>
        <p className="mt-1 text-sm" style={{ color: "var(--text-secondary)" }}>
          Postman-style suites of API test cases run against Boomi-published endpoints.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="grid grid-cols-1 gap-3 rounded-lg border p-4 sm:grid-cols-2"
        style={{ borderColor: "var(--border)", background: "var(--surface-1)" }}
      >
        <label className="block text-sm">
          <span style={{ color: "var(--text-secondary)" }}>Name</span>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
            className="mt-1 w-full rounded-md border px-3 py-1.5 text-sm"
            style={{ borderColor: "var(--border)", background: "var(--page-plane)", color: "var(--text-primary)" }}
          />
        </label>
        <label className="block text-sm">
          <span style={{ color: "var(--text-secondary)" }}>Environment</span>
          <select
            value={environmentId}
            onChange={(e) => setEnvironmentId(e.target.value)}
            className="mt-1 w-full rounded-md border px-3 py-1.5 text-sm"
            style={{ borderColor: "var(--border)", background: "var(--page-plane)", color: "var(--text-primary)" }}
          >
            <option value="">None</option>
            {environments.map((env) => (
              <option key={env.id} value={env.id}>
                {env.name}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm sm:col-span-2">
          <span style={{ color: "var(--text-secondary)" }}>Description</span>
          <input
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            className="mt-1 w-full rounded-md border px-3 py-1.5 text-sm"
            style={{ borderColor: "var(--border)", background: "var(--page-plane)", color: "var(--text-primary)" }}
          />
        </label>
        {error && (
          <p className="sm:col-span-2 text-sm" style={{ color: "var(--status-critical)" }}>
            {error}
          </p>
        )}
        <div className="sm:col-span-2">
          <button
            type="submit"
            className="rounded-md px-4 py-2 text-sm font-medium text-white"
            style={{ background: "var(--series-1)" }}
          >
            Create Suite
          </button>
        </div>
      </form>

      <Table
        columns={[
          { key: "name", header: "Name" },
          { key: "description", header: "Description" },
          { key: "environment_id", header: "Environment", render: (r) => r.environment_id ?? "—" },
        ]}
        rows={suites}
        onRowClick={(row) => navigate(`/test-suites/${row.id}`)}
        emptyMessage="No test suites yet — create one above."
      />
    </div>
  );
}
