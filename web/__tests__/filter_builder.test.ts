/**
 * FE3.2 — filter-draft validation + helpers (pure, no DOM).
 *
 * `validateFilterDraft` is the client-side fail-fast mirror of the backend create/edit
 * validators (the backend stays authoritative and re-validates). It must reject an empty
 * name, a founder-only / unknown signal type, an out-of-range confidence, and too many
 * instruments — so the UI never sends an obviously-invalid draft and a founder-only signal
 * can't slip through (B-CMP-3 / allowlist defense-in-depth).
 */
import { describe, expect, it } from "vitest";

import { assertDescriptive } from "../lib/advice_copy_check";
import {
  parseInstruments,
  signalLabel,
  validateFilterDraft,
  type FilterDraft,
} from "../components/FilterBuilder";

const VALID: FilterDraft = {
  filter_name: "My NIFTY watch",
  instruments: ["NIFTY", "RELIANCE"],
  signal_types: ["OI_SPIKE", "PCR_EXTREME"],
  min_confidence: 70,
};

describe("validateFilterDraft", () => {
  it("accepts a well-formed paid draft", () => {
    const r = validateFilterDraft(VALID);
    expect(r.ok).toBe(true);
    expect(r.errors).toEqual([]);
  });

  it("rejects an empty filter name", () => {
    const r = validateFilterDraft({ ...VALID, filter_name: "   " });
    expect(r.ok).toBe(false);
    expect(r.errors.join(" ")).toMatch(/name is required/i);
  });

  it("rejects a founder-only / unknown signal type", () => {
    const r = validateFilterDraft({ ...VALID, signal_types: ["OI_SPIKE", "GEX_FLIP"] });
    expect(r.ok).toBe(false);
    expect(r.errors.join(" ")).toMatch(/not available on your plan/i);
  });

  it("rejects confidence below the paid floor of 60", () => {
    const r = validateFilterDraft({ ...VALID, min_confidence: 55 });
    expect(r.ok).toBe(false);
    expect(r.errors.join(" ")).toMatch(/between 60 and 100/i);
  });

  it("rejects confidence above 100", () => {
    expect(validateFilterDraft({ ...VALID, min_confidence: 101 }).ok).toBe(false);
  });

  it("rejects more than 50 instruments", () => {
    const many = Array.from({ length: 51 }, (_, i) => `SYM${i}`);
    const r = validateFilterDraft({ ...VALID, instruments: many });
    expect(r.ok).toBe(false);
    expect(r.errors.join(" ")).toMatch(/at most 50 instruments/i);
  });
});

describe("parseInstruments", () => {
  it("splits on commas/spaces and upper-cases", () => {
    expect(parseInstruments("nifty, reliance  tcs")).toEqual(["NIFTY", "RELIANCE", "TCS"]);
  });

  it("drops empty tokens", () => {
    expect(parseInstruments(" , , ")).toEqual([]);
  });
});

describe("signalLabel — B-AI-1 safe display", () => {
  it("maps INSIDER_BUY to a label with no banned 'buy' token", () => {
    const label = signalLabel("INSIDER_BUY");
    expect(label).toBe("Insider Purchase");
    expect(() => assertDescriptive([label])).not.toThrow();
  });

  it("falls back to a lower-cased token for an unknown value (no raw banned token)", () => {
    expect(signalLabel("OI_SPIKE")).toBe("OI Spike");
    expect(() => assertDescriptive([signalLabel("SOME_NEW_TYPE")])).not.toThrow();
  });
});
