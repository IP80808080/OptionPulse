/**
 * "Coming soon" shell — FE1.6. Shown for an entitled tier when a view has NO backing
 * derived state (the backend returned `coming_soon`). Renders a labelled placeholder — never
 * a fabricated value (B-AI-3). Plain Server Component (no client payload). Descriptive copy
 * only (B-AI-1).
 */
export function ComingSoon({ title, symbol }: { title: string; symbol?: string }) {
  const label = symbol ? `${title} ${symbol}` : title;
  return (
    <div
      className="op-card"
      role="group"
      aria-label={`${label} — coming soon`}
      style={{ borderStyle: "dashed", background: "var(--op-ground-2)" }}
    >
      <p
        style={{
          margin: 0,
          fontSize: 12,
          fontWeight: 600,
          letterSpacing: "0.08em",
          textTransform: "uppercase",
          color: "var(--op-faint)",
        }}
      >
        Coming soon
      </p>
      <p style={{ margin: "8px 0 0", fontSize: 16, fontWeight: 600 }}>{label}</p>
      <p style={{ margin: "6px 0 0", fontSize: 14, color: "var(--op-muted)" }}>
        No data is available for this view yet.
      </p>
    </div>
  );
}
