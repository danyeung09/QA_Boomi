import { useEffect, useState } from "react";
import { api, session } from "../api/client.js";

/** Shows the app once the server grants access, or a sign-in form if it needs a password. */
export default function AuthGate({ children }) {
  const [state, setState] = useState("checking"); // checking | signed-out | ready | failed
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  const check = async () => {
    try {
      await api.checkAccess();
      setState("ready");
      return true;
    } catch (err) {
      // On a 401, onUnauthorized has already switched to the sign-in form.
      setState((current) => (current === "signed-out" ? current : "failed"));
      setError(err.message);
      return false;
    }
  };

  useEffect(() => {
    session.onUnauthorized = () => setState("signed-out");
    check().then(() => setError((message) => (message === "Please sign in." ? "" : message)));
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    session.setPassword(password);
    if (await check()) setPassword("");
    else if (!session.hasPassword()) setError("Incorrect password.");
  };

  if (state === "ready") return children;
  if (state === "checking") return null;
  if (state === "failed") {
    return <p className="p-8" style={{ color: "var(--status-critical)" }}>{error}</p>;
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="mx-auto mt-24 max-w-sm space-y-4 rounded-lg border p-6"
      style={{ borderColor: "var(--border)", background: "var(--surface-1)" }}
    >
      <h1 className="text-lg font-semibold">QA Boomi</h1>
      <label className="block text-sm">
        <span style={{ color: "var(--text-secondary)" }}>Password</span>
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete="current-password"
          autoFocus
          required
          className="mt-1 w-full rounded-md border px-3 py-1.5 text-sm"
          style={{ borderColor: "var(--border)", background: "var(--page-plane)", color: "var(--text-primary)" }}
        />
      </label>
      {error && <p className="text-sm" style={{ color: "var(--status-critical)" }}>{error}</p>}
      <button type="submit" className="rounded-md px-4 py-2 text-sm font-medium text-white" style={{ background: "var(--series-1)" }}>
        Sign in
      </button>
    </form>
  );
}
