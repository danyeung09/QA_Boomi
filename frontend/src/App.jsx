import { NavLink, Route, Routes } from "react-router-dom";
import { session } from "./api/client.js";
import AuthGate from "./components/AuthGate.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Environments from "./pages/Environments.jsx";
import Executions from "./pages/Executions.jsx";
import Schedules from "./pages/Schedules.jsx";
import TestRunDetail from "./pages/TestRunDetail.jsx";
import TestRuns from "./pages/TestRuns.jsx";
import TestSuiteDetail from "./pages/TestSuiteDetail.jsx";
import TestSuites from "./pages/TestSuites.jsx";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard" },
  { to: "/test-suites", label: "Test Suites" },
  { to: "/test-runs", label: "Test Runs" },
  { to: "/executions", label: "Executions" },
  { to: "/schedules", label: "Schedules" },
  { to: "/environments", label: "Environments" },
];

function signOut() {
  session.clear();
  session.onUnauthorized();
}

export default function App() {
  return (
    <AuthGate>
      <Shell />
    </AuthGate>
  );
}

function Shell() {
  return (
    <div className="min-h-screen">
      <header className="border-b" style={{ borderColor: "var(--border)", background: "var(--surface-1)" }}>
        <div className="mx-auto flex max-w-6xl items-center gap-8 px-6 py-4">
          <span className="text-lg font-semibold">QA Boomi</span>
          <nav className="flex gap-1">
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) =>
                  `rounded-md px-3 py-1.5 text-sm font-medium ${isActive ? "" : ""}`
                }
                style={({ isActive }) => ({
                  color: isActive ? "var(--text-primary)" : "var(--text-secondary)",
                  background: isActive ? "var(--page-plane)" : "transparent",
                })}
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
          {session.hasPassword() && (
            <button onClick={signOut} className="ml-auto text-sm" style={{ color: "var(--text-secondary)" }}>
              Sign out
            </button>
          )}
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-6 py-8">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/test-suites" element={<TestSuites />} />
          <Route path="/test-suites/:suiteId" element={<TestSuiteDetail />} />
          <Route path="/test-runs" element={<TestRuns />} />
          <Route path="/test-runs/:runId" element={<TestRunDetail />} />
          <Route path="/executions" element={<Executions />} />
          <Route path="/schedules" element={<Schedules />} />
          <Route path="/environments" element={<Environments />} />
        </Routes>
      </main>
    </div>
  );
}
