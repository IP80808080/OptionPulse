/**
 * Alert filters dashboard route (Server Component) — FE3.2 (ADR-0027).
 *
 * Tier is resolved SERVER-SIDE (`getSession()`). Only a paid/founder session fetches the
 * user's filters and renders the builder; a trial/anon caller gets the locked teaser WITHOUT
 * any fetch — so no filter data enters the response, DOM, or hydration JSON (B-CMP-3). The
 * entitlement decision is the pure `isManageEntitled`, unit-tested. The browser-facing
 * mutation path is the same-origin `/api/filters` BFF route handlers (cookie + `OP_API_BASE`
 * server-side only, B-SEC-1).
 */
import { bffFetch } from "@/lib/api";
import { getSession } from "@/lib/session";
import { LockedPanel } from "@/components/LockedPanel";
import {
  FilterBuilder,
  isManageEntitled,
  type UserFilter,
} from "@/components/FilterBuilder";

// Tier-specific + per-user → never statically cached.
export const dynamic = "force-dynamic";

async function fetchFilters(): Promise<UserFilter[]> {
  try {
    const res = await bffFetch("/api/v1/filters");
    if (!res.ok) return [];
    const data: unknown = await res.json();
    const filters = (data as { filters?: unknown })?.filters;
    return Array.isArray(filters) ? (filters as UserFilter[]) : [];
  } catch {
    return [];
  }
}

const styles: Record<string, React.CSSProperties> = {
  main: { maxWidth: 880, margin: "0 auto", padding: "48px 24px" },
  kicker: {
    textTransform: "uppercase",
    letterSpacing: "0.12em",
    fontSize: 13,
    color: "#E4002B",
    fontWeight: 600,
    margin: 0,
  },
  h1: { fontSize: 32, lineHeight: 1.15, fontWeight: 700, margin: "8px 0 8px" },
  lede: { fontSize: 15, color: "#444444", margin: "0 0 24px" },
};

export default async function FiltersPage() {
  const { tier } = await getSession();

  // Fetch the user's filters ONLY for an entitled tier (B-CMP-3) — no fetch for trial/anon.
  const filters = isManageEntitled(tier) ? await fetchFilters() : [];

  return (
    <main style={styles.main}>
      <p style={styles.kicker}>Alert management</p>
      <h1 style={styles.h1}>Filters</h1>
      <p style={styles.lede}>
        Choose which order-flow detections reach you, by instrument, detection type, and
        minimum confidence.
      </p>

      {isManageEntitled(tier) ? (
        <FilterBuilder initialFilters={filters} />
      ) : (
        <LockedPanel
          category="Alert filters"
          note="Custom alert filters are available on a paid plan. Sign in with an active subscription to create and manage your filters."
        />
      )}
    </main>
  );
}
