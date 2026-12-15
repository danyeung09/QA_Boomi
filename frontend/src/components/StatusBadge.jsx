const STATUS_STYLES = {
  pass: { color: "var(--status-good)", label: "Pass", icon: "✓" },
  fail: { color: "var(--status-critical)", label: "Fail", icon: "✗" },
  error: { color: "var(--status-serious)", label: "Error", icon: "!" },
  running: { color: "var(--status-warning)", label: "Running", icon: "•" },
};

export default function StatusBadge({ status }) {
  const style = STATUS_STYLES[status] || { color: "var(--text-muted)", label: status, icon: "" };
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium"
      style={{ borderColor: "var(--border)", color: style.color }}
    >
      <span aria-hidden="true">{style.icon}</span>
      {style.label}
    </span>
  );
}
