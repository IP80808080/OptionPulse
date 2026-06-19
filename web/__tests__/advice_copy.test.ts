/**
 * B-AI-1 frontend copy gate test. Scans EVERY user-facing / SEO / JSON-LD string for
 * directive tokens and fails CI if one slips in. Also asserts the checker itself
 * catches a planted violation (so the gate can't silently rot).
 */
import { describe, expect, it } from "vitest";

import {
  assertDescriptive,
  findAdviceViolations,
  NARRATIVE_BANNED_TOKENS,
  screenNarrative,
} from "../lib/advice_copy_check";
import {
  buildMetadata,
  LANDING_COPY,
  organizationJsonLd,
  SITE,
  webApplicationJsonLd,
} from "../lib/seo";

// Everything the public site renders or emits as metadata.
const ALL_SURFACE = {
  site: SITE,
  landing: LANDING_COPY,
  metadata: buildMetadata(),
  organizationJsonLd: organizationJsonLd(),
  webApplicationJsonLd: webApplicationJsonLd(),
};

describe("B-AI-1 frontend copy gate", () => {
  it("no UI / SEO / JSON-LD string contains a directive token", () => {
    const violations = findAdviceViolations(ALL_SURFACE);
    expect(violations).toEqual([]);
  });

  it("assertDescriptive does not throw on the real surface", () => {
    expect(() => assertDescriptive(ALL_SURFACE)).not.toThrow();
  });

  it("catches a planted directive token (gate is live)", () => {
    const bad = { copy: "Our analysts recommend you buy Nifty calls now." };
    const violations = findAdviceViolations(bad);
    expect(violations.length).toBeGreaterThan(0);
    expect(violations.map((v) => v.token)).toContain("recommend");
  });

  it("does not false-positive on descriptive phrasing", () => {
    const ok = {
      a: "Open interest rose 5x the five-day average at the 21500 strike.",
      b: "India VIX crossed 20; PCR reached 1.6.",
    };
    expect(findAdviceViolations(ok)).toEqual([]);
  });
});

describe("B-AI-1 dynamic-narrative screen (BUG-F3/F16/19)", () => {
  it("withholds a narrative carrying a backend directive token", () => {
    // "suggests" is in the backend _PROHIBITED set but NOT in the curated static
    // BANNED_TOKENS — the narrative screen must still catch it (no drift below backend).
    expect(screenNarrative("OI suggests upside ahead.")).toBe(
      "Description withheld pending review.",
    );
    expect(screenNarrative("This forecast points higher.")).toBe(
      "Description withheld pending review.",
    );
  });

  it("passes a purely descriptive narrative unchanged", () => {
    const text = "NIFTY 18000CE OI added 45L in 15 minutes; India VIX 16.2.";
    expect(screenNarrative(text)).toBe(text);
  });

  it("returns null for empty narrative", () => {
    expect(screenNarrative(undefined)).toBeNull();
    expect(screenNarrative("")).toBeNull();
  });

  it("narrative token set is single-sourced from the backend mirror", () => {
    // The backend-aligned mirror must include backend-only inflections that the static
    // marketing-copy list omits — proving the screen is not the weaker static list.
    expect(NARRATIVE_BANNED_TOKENS).toContain("suggests");
    expect(NARRATIVE_BANNED_TOKENS).toContain("indicates");
    expect(NARRATIVE_BANNED_TOKENS.length).toBeGreaterThan(30);
  });

  it("screen output itself passes the screen (idempotent, no banned token)", () => {
    const withheld = "Description withheld pending review.";
    expect(screenNarrative(withheld)).toBe(withheld);
  });
});
