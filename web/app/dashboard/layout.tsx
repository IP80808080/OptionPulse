/**
 * Dashboard layout + alert-management nav — FE3.4 (ADR-0027).
 *
 * Wraps every `/dashboard/*` route with a nav linking the three FE3 alert-management
 * surfaces — Filters, Signal history, Delivery preferences. The nav is a plain Server
 * Component (no client payload); each linked route remains INDEPENDENTLY SSR tier-gated
 * (`getSession()` per page), so the nav is just navigation — it grants no access (B-CMP-3).
 * Copy is descriptive-only (B-AI-1).
 */
import type { ReactNode } from "react";

/** The three FE3 alert-management surfaces. Labels are descriptive-only (B-AI-1). */
export const NAV_LINKS: ReadonlyArray<{ href: string; label: string }> = [
  { href: "/dashboard/filters", label: "Filters" },
  { href: "/dashboard/history", label: "Signal history" },
  { href: "/dashboard/preferences", label: "Delivery preferences" },
];

const styles: Record<string, React.CSSProperties> = {
  nav: {
    borderBottom: "1px solid #e5e5e5",
    background: "#ffffff",
  },
  inner: {
    maxWidth: 880,
    margin: "0 auto",
    padding: "0 24px",
    display: "flex",
    gap: 24,
    flexWrap: "wrap",
  },
  link: {
    display: "inline-block",
    padding: "16px 0",
    fontSize: 14,
    fontWeight: 600,
    color: "#111111",
    textDecoration: "none",
  },
};

export default function DashboardLayout({ children }: { children: ReactNode }) {
  return (
    <>
      <nav aria-label="Alert management" style={styles.nav}>
        <div style={styles.inner}>
          {NAV_LINKS.map((l) => (
            <a key={l.href} href={l.href} style={styles.link}>
              {l.label}
            </a>
          ))}
        </div>
      </nav>
      {children}
    </>
  );
}
