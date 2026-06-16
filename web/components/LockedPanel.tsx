/**
 * Locked-tier teaser panel — FE1.5. Shown when the caller's tier is NOT entitled to a
 * panel. Carries ONLY a category label (and optional symbol) plus a descriptive note —
 * NEVER a restricted numeric value (B-CMP-3). A plain Server Component (no "use client")
 * so it renders server-side with no client payload at all.
 *
 * Accessibility: the group is announced as locked (`aria-label … — locked`,
 * `aria-disabled`), so a screen-reader user is told the panel is gated, not just shown a
 * lock glyph. Copy is descriptive-only (B-AI-1).
 */
export function LockedPanel({
  category,
  symbol,
  note,
}: {
  category: string;
  symbol?: string;
  note?: string;
}) {
  const label = symbol ? `${category} ${symbol}` : category;
  return (
    <div
      role="group"
      aria-label={`${label} — locked`}
      aria-disabled="true"
      style={{
        border: "1px dashed #d0d0d0",
        borderRadius: 4,
        padding: 20,
        background: "#fafafa",
      }}
    >
      <p
        style={{
          margin: 0,
          fontSize: 12,
          textTransform: "uppercase",
          letterSpacing: "0.08em",
          fontWeight: 600,
          color: "#666666",
        }}
      >
        <span aria-hidden="true" style={{ marginRight: 8 }}>
          🔒
        </span>
        Locked
      </p>
      <p style={{ margin: "8px 0 0", fontSize: 16, fontWeight: 600 }}>
        {label}
      </p>
      {note ? (
        <p style={{ margin: "6px 0 0", fontSize: 14, color: "#444444" }}>
          {note}
        </p>
      ) : null}
    </div>
  );
}
