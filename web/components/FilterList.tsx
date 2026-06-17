"use client";

/**
 * Existing-filters list (client) — FE3.2. Renders a paid subscriber's own active filters
 * with edit / delete affordances. Descriptive-only copy (B-AI-1); detection types render
 * via the safe `signalLabel` map (no directive "buy" token). The list is the backend's
 * view — after any mutation the parent re-reads `/api/filters` as the source of truth, so a
 * delete that the backend rejects (404, not owned) never optimistically removes a row.
 */
import { signalLabel, type UserFilter } from "./FilterBuilder";

const styles: Record<string, React.CSSProperties> = {
  empty: { fontSize: 14, color: "#666666" },
  row: { borderTop: "1px solid #e5e5e5", padding: "12px 0" },
  name: { margin: 0, fontWeight: 600, fontSize: 15 },
  meta: { margin: "4px 0 0", fontSize: 13, color: "#444444" },
  actions: { marginTop: 8, display: "flex", gap: 8 },
  btn: { fontSize: 13, padding: "4px 10px", border: "1px solid #d0d0d0", borderRadius: 4, background: "#fff", cursor: "pointer" },
};

export function FilterList({
  filters,
  onEdit,
  onDelete,
  busy,
}: {
  filters: UserFilter[];
  onEdit: (f: UserFilter) => void;
  onDelete: (id: number) => void;
  busy?: boolean;
}) {
  if (filters.length === 0) {
    return <p style={styles.empty}>You have no saved filters yet.</p>;
  }
  return (
    <ul aria-label="Your filters" style={{ listStyle: "none", margin: 0, padding: 0 }}>
      {filters.map((f) => (
        <li key={f.id} style={styles.row}>
          <p style={styles.name}>{f.filter_name}</p>
          <p style={styles.meta}>
            {f.instruments.length > 0 ? f.instruments.join(", ") : "All instruments"}
            {" · "}
            {f.signal_types.length > 0
              ? f.signal_types.map(signalLabel).join(", ")
              : "All detection types"}
            {" · "}
            Confidence {f.min_confidence}+
          </p>
          <div style={styles.actions}>
            <button type="button" style={styles.btn} disabled={busy} onClick={() => onEdit(f)}>
              Edit
            </button>
            <button
              type="button"
              style={styles.btn}
              disabled={busy}
              aria-label={`Delete filter ${f.filter_name}`}
              onClick={() => onDelete(f.id)}
            >
              Delete
            </button>
          </div>
        </li>
      ))}
    </ul>
  );
}
