/**
 * FE3.2 — alert-filter tier gating + descriptive-only copy.
 *
 * Tier gate (B-CMP-3): only paid/founder may manage filters; the page calls `isManageEntitled`
 * server-side and fetches the user's filters ONLY when entitled — a trial/anon caller fetches
 * nothing, so no filter data enters its DOM/hydration. We assert the pure gate here (the
 * page's fetch is guarded by exactly this predicate).
 *
 * B-AI-1: every user-facing FE3.2 string (page copy, form labels, error messages, list copy,
 * and the detection-type DISPLAY labels) is descriptive-only — notably `INSIDER_BUY` renders
 * as "Insider Purchase", never "Insider Buy".
 */
import { describe, expect, it } from "vitest";

import { assertDescriptive } from "../lib/advice_copy_check";
import {
  isManageEntitled,
  PAID_SIGNAL_TYPES,
  SIGNAL_LABELS,
  type ManageTier,
} from "../components/FilterBuilder";

// Every user-facing FE3.2 string. Keep in sync with the page / FilterBuilder / FilterList.
const FILTERS_COPY = [
  // page
  "Alert management", "Filters",
  "Choose which order-flow detections reach you, by instrument, detection type, and minimum confidence.",
  "Alert filters",
  "Custom alert filters are available on a paid plan. Sign in with an active subscription to create and manage your filters.",
  // builder form
  "Filter name", "Instruments (comma-separated)", "Detection types", "Minimum confidence",
  "Create filter", "Save changes",
  // builder errors
  "A filter name is required.", "Filter name is at most 100 characters.",
  "At most 50 instruments per filter.",
  "One or more selected detection types is not available on your plan.",
  "Minimum confidence must be between 60 and 100.",
  "You can keep at most 5 active filters.", "Could not save the filter.",
  // list
  "You have no saved filters yet.", "All instruments", "All detection types",
  "Your filters", "Edit", "Delete",
  // detection-type display labels
  ...Object.values(SIGNAL_LABELS),
];

describe("B-AI-1 — FE3.2 filter copy is descriptive-only", () => {
  it("contains no directive token (incl. the INSIDER_BUY label)", () => {
    expect(() => assertDescriptive(FILTERS_COPY)).not.toThrow();
  });

  it("labels INSIDER_BUY without the banned 'buy' token", () => {
    expect(SIGNAL_LABELS.INSIDER_BUY).toBe("Insider Purchase");
    expect(() => assertDescriptive(Object.values(SIGNAL_LABELS))).not.toThrow();
  });
});

describe("isManageEntitled — B-CMP-3 gate", () => {
  it("admits only paid and founder", () => {
    expect(isManageEntitled("paid")).toBe(true);
    expect(isManageEntitled("founder")).toBe(true);
  });

  it("locks out trial and anon (they fetch no filter data)", () => {
    for (const tier of ["trial", "anon"] as ManageTier[]) {
      expect(isManageEntitled(tier)).toBe(false);
    }
  });
});

describe("paid signal allowlist", () => {
  it("excludes founder-only signals (e.g. GEX_FLIP) from the selectable set", () => {
    expect(PAID_SIGNAL_TYPES).not.toContain("GEX_FLIP");
    expect(PAID_SIGNAL_TYPES).not.toContain("OI_VELOCITY");
    expect(PAID_SIGNAL_TYPES).toContain("OI_SPIKE");
  });

  it("has a display label for every selectable signal type", () => {
    for (const s of PAID_SIGNAL_TYPES) {
      expect(SIGNAL_LABELS[s], `missing label for ${s}`).toBeTruthy();
    }
  });
});
