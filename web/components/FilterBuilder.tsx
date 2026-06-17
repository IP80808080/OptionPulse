"use client";

/**
 * Alert filter builder (client) — FE3.2 (ADR-0027).
 *
 * A paid/founder subscriber creates / edits / deletes their OWN alert filters. All writes
 * go to the same-origin BFF route handlers (`/api/filters`, `/api/filters/[id]`) which
 * proxy to the FastAPI `/api/v1/filters` CRUD via `bffFetch` server-side — the session
 * cookie and `OP_API_BASE` never enter this client bundle (B-SEC-1). Ownership + tier are
 * enforced by the backend (`require_tier('paid')`, `WHERE id AND user_id`); this component
 * never sends a user_id (IDOR closed server-side, B-CMP-3).
 *
 * The signal-type picker offers ONLY the paid subset (`PAID_SIGNAL_TYPES`); a founder-only
 * signal (e.g. GEX_FLIP) is never selectable, and the backend re-validates regardless. All
 * display copy is descriptive-only (B-AI-1) — note `INSIDER_BUY` is labelled "Insider
 * Purchase" so the rendered label carries no directive "buy" token.
 */
import { useState } from "react";

import { FilterList } from "./FilterList";

/** The paid-tier signal allowlist (mirrors backend `ALLOWED_SIGNAL_TYPES`; the backend is
 *  authoritative and re-validates — a drift just yields a safe 400, never an escalation). */
export const PAID_SIGNAL_TYPES: readonly string[] = [
  "OI_SPIKE", "PCR_EXTREME", "BLOCK_DEAL", "BULK_DEAL", "FII_CAPITULATION",
  "FII_ACCUMULATION", "SHORT_COVER", "LONG_UNWIND", "PUT_WRITING", "CALL_WRITING",
  "DELIVERY_SPIKE", "INSIDER_BUY", "MAX_PAIN_DIVERGENCE", "INDIA_VIX_THRESHOLD",
  "EXPIRY_SETUP",
];

/** Descriptive-only display labels (B-AI-1). `INSIDER_BUY` MUST NOT render as "Insider
 *  Buy" — the word "buy" is a banned directive token — so it is labelled "Insider Purchase". */
export const SIGNAL_LABELS: Readonly<Record<string, string>> = {
  OI_SPIKE: "OI Spike",
  PCR_EXTREME: "PCR Extreme",
  BLOCK_DEAL: "Block Deal",
  BULK_DEAL: "Bulk Deal",
  FII_CAPITULATION: "FII Capitulation",
  FII_ACCUMULATION: "FII Accumulation",
  SHORT_COVER: "Short Cover",
  LONG_UNWIND: "Long Unwind",
  PUT_WRITING: "Put Writing",
  CALL_WRITING: "Call Writing",
  DELIVERY_SPIKE: "Delivery Spike",
  INSIDER_BUY: "Insider Purchase",
  MAX_PAIN_DIVERGENCE: "Max Pain Divergence",
  INDIA_VIX_THRESHOLD: "India VIX Threshold",
  EXPIRY_SETUP: "Expiry Setup",
};

export const MIN_CONFIDENCE = 60; // paid floor
export const MAX_CONFIDENCE = 100;
export const MAX_INSTRUMENTS = 50;
export const MAX_ACTIVE_FILTERS = 5;

/** A descriptive display label for a signal type; falls back to a title-cased token only
 *  for unknown values (the known paid set is fully mapped above, so the fallback is dead in
 *  practice — it exists so an unexpected value never renders a raw banned token). */
export function signalLabel(value: string): string {
  return SIGNAL_LABELS[value] ?? value.replace(/_/g, " ").toLowerCase();
}

export type ManageTier = "founder" | "paid" | "trial" | "anon";

/** Only an active paid subscriber (or the founder) may manage filters (B-CMP-3). Mirrors
 *  the backend `require_tier('paid')`; trial/anon get the locked teaser, never this form. */
export function isManageEntitled(tier: ManageTier): boolean {
  return tier === "founder" || tier === "paid";
}

export interface FilterDraft {
  filter_name: string;
  instruments: string[];
  signal_types: string[];
  min_confidence: number;
  is_index_only?: boolean;
}

export interface UserFilter extends FilterDraft {
  id: number;
  min_notional?: number | null;
}

/** Client-side pre-submit validation mirroring the backend create/edit validators. The
 *  instrument paid-universe check stays server-side (the universe is hundreds of symbols);
 *  the backend re-validates everything and returns 400 — this is fail-fast UX, not the gate. */
export function validateFilterDraft(draft: FilterDraft): { ok: boolean; errors: string[] } {
  const errors: string[] = [];
  const name = (draft.filter_name ?? "").trim();
  if (!name) errors.push("A filter name is required.");
  if (name.length > 100) errors.push("Filter name is at most 100 characters.");
  if (draft.instruments.length > MAX_INSTRUMENTS) {
    errors.push(`At most ${MAX_INSTRUMENTS} instruments per filter.`);
  }
  const unknownSignals = draft.signal_types.filter((s) => !PAID_SIGNAL_TYPES.includes(s));
  if (unknownSignals.length > 0) {
    errors.push("One or more selected detection types is not available on your plan.");
  }
  if (
    draft.min_confidence < MIN_CONFIDENCE ||
    draft.min_confidence > MAX_CONFIDENCE
  ) {
    errors.push(`Minimum confidence must be between ${MIN_CONFIDENCE} and ${MAX_CONFIDENCE}.`);
  }
  return { ok: errors.length === 0, errors };
}

/** Parse a comma/space-separated instrument entry into upper-cased symbols. */
export function parseInstruments(raw: string): string[] {
  return raw
    .split(/[\s,]+/)
    .map((s) => s.trim().toUpperCase())
    .filter(Boolean);
}

const EMPTY_DRAFT: FilterDraft = {
  filter_name: "",
  instruments: [],
  signal_types: [],
  min_confidence: MIN_CONFIDENCE,
  is_index_only: false,
};

// ── component ───────────────────────────────────────────────────────────────────────

const styles: Record<string, React.CSSProperties> = {
  card: { border: "1px solid #e5e5e5", borderRadius: 6, padding: 20, marginBottom: 24 },
  label: { display: "block", fontSize: 13, fontWeight: 600, margin: "12px 0 4px" },
  input: { width: "100%", padding: "8px 10px", fontSize: 14, border: "1px solid #d0d0d0", borderRadius: 4 },
  chips: { display: "flex", flexWrap: "wrap", gap: 8, marginTop: 4 },
  chip: { fontSize: 13, padding: "4px 8px", border: "1px solid #d0d0d0", borderRadius: 4, cursor: "pointer", background: "#fff" },
  chipOn: { fontSize: 13, padding: "4px 8px", border: "1px solid #E4002B", borderRadius: 4, cursor: "pointer", background: "#E4002B", color: "#fff" },
  primary: { marginTop: 16, padding: "8px 16px", fontSize: 14, fontWeight: 600, color: "#fff", background: "#E4002B", border: "none", borderRadius: 4, cursor: "pointer" },
  error: { marginTop: 12, fontSize: 13, color: "#b00020" },
};

export function FilterBuilder({ initialFilters }: { initialFilters: UserFilter[] }) {
  const [filters, setFilters] = useState<UserFilter[]>(initialFilters);
  const [draft, setDraft] = useState<FilterDraft>(EMPTY_DRAFT);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);

  async function refresh() {
    const res = await fetch("/api/filters", { cache: "no-store" });
    if (res.ok) {
      const data = (await res.json()) as { filters?: UserFilter[] };
      setFilters(Array.isArray(data.filters) ? data.filters : []);
    }
  }

  function toggleSignal(value: string) {
    setDraft((d) => ({
      ...d,
      signal_types: d.signal_types.includes(value)
        ? d.signal_types.filter((s) => s !== value)
        : [...d.signal_types, value],
    }));
  }

  async function submit() {
    const v = validateFilterDraft(draft);
    if (!v.ok) {
      setErrors(v.errors);
      return; // keep the form state — do not clear the draft
    }
    if (editingId === null && filters.length >= MAX_ACTIVE_FILTERS) {
      setErrors([`You can keep at most ${MAX_ACTIVE_FILTERS} active filters.`]);
      return;
    }
    setBusy(true);
    setErrors([]);
    const path = editingId === null ? "/api/filters" : `/api/filters/${editingId}`;
    const method = editingId === null ? "POST" : "PUT";
    try {
      const res = await fetch(path, {
        method,
        headers: { "content-type": "application/json" },
        body: JSON.stringify(draft),
      });
      if (!res.ok) {
        const detail = await res.json().catch(() => ({}));
        setErrors([typeof detail?.detail === "string" ? detail.detail : "Could not save the filter."]);
        return; // keep the entered form state
      }
      setDraft(EMPTY_DRAFT);
      setEditingId(null);
      await refresh();
    } finally {
      setBusy(false);
    }
  }

  function edit(f: UserFilter) {
    setEditingId(f.id);
    setErrors([]);
    setDraft({
      filter_name: f.filter_name,
      instruments: f.instruments,
      signal_types: f.signal_types,
      min_confidence: f.min_confidence,
      is_index_only: f.is_index_only,
    });
  }

  async function remove(id: number) {
    setBusy(true);
    try {
      const res = await fetch(`/api/filters/${id}`, { method: "DELETE" });
      if (res.ok) await refresh();
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-label="Alert filters">
      <form
        style={styles.card}
        onSubmit={(e) => {
          e.preventDefault();
          void submit();
        }}
      >
        <label style={styles.label} htmlFor="filter_name">Filter name</label>
        <input
          id="filter_name"
          style={styles.input}
          value={draft.filter_name}
          maxLength={100}
          onChange={(e) => setDraft((d) => ({ ...d, filter_name: e.target.value }))}
        />

        <label style={styles.label} htmlFor="instruments">Instruments (comma-separated)</label>
        <input
          id="instruments"
          style={styles.input}
          defaultValue={draft.instruments.join(", ")}
          key={editingId ?? "new"}
          onChange={(e) => setDraft((d) => ({ ...d, instruments: parseInstruments(e.target.value) }))}
        />

        <span style={styles.label}>Detection types</span>
        <div style={styles.chips} role="group" aria-label="Detection types">
          {PAID_SIGNAL_TYPES.map((s) => {
            const on = draft.signal_types.includes(s);
            return (
              <button
                type="button"
                key={s}
                aria-pressed={on}
                style={on ? styles.chipOn : styles.chip}
                onClick={() => toggleSignal(s)}
              >
                {signalLabel(s)}
              </button>
            );
          })}
        </div>

        <label style={styles.label} htmlFor="min_confidence">
          Minimum confidence ({draft.min_confidence})
        </label>
        <input
          id="min_confidence"
          type="range"
          min={MIN_CONFIDENCE}
          max={MAX_CONFIDENCE}
          value={draft.min_confidence}
          onChange={(e) => setDraft((d) => ({ ...d, min_confidence: Number(e.target.value) }))}
        />

        <button type="submit" style={styles.primary} disabled={busy}>
          {editingId === null ? "Create filter" : "Save changes"}
        </button>
        {errors.length > 0 ? (
          <ul style={styles.error} aria-live="polite">
            {errors.map((msg, i) => (
              <li key={i}>{msg}</li>
            ))}
          </ul>
        ) : null}
      </form>

      <FilterList filters={filters} onEdit={edit} onDelete={(id) => void remove(id)} busy={busy} />
    </section>
  );
}
