/**
 * B-AI-1 frontend copy gate test. Scans EVERY user-facing / SEO / JSON-LD string for
 * directive tokens and fails CI if one slips in. Also asserts the checker itself
 * catches a planted violation (so the gate can't silently rot).
 */
import { describe, expect, it } from "vitest";

import {
  assertDescriptive,
  findAdviceViolations,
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
