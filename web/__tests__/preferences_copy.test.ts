/**
 * FE3.4 — delivery-preferences tier gate + read-only channel state + descriptive-only copy.
 *
 * Gate (B-CMP-3): only paid/founder see the preferences view; `deliveryStateForTier` returns
 * channel state ONLY for an entitled tier — a trial/anon caller gets an empty list, so no
 * channel state can reach a locked caller's DOM/hydration (the page renders the locked teaser
 * instead, decided server-side).
 *
 * Read-only (acceptance #2): the daily-cap display value mirrors the backend constant; there
 * is no write path asserted anywhere (the component exposes none).
 *
 * B-AI-1: every user-facing FE3.4 string (page copy, channel labels/details, the read-only
 * note, the nav labels, and the locked teaser) is descriptive-only.
 */
import { describe, expect, it } from "vitest";

import { assertDescriptive } from "../lib/advice_copy_check";
import {
  DAILY_EMAIL_CAP,
  deliveryStateForTier,
  isPrefsEntitled,
  type PrefTier,
} from "../components/DeliveryPreferences";
import { NAV_LINKS } from "../app/dashboard/layout";

// Every user-facing FE3.4 string. Keep in sync with the page / DeliveryPreferences / layout.
const PREFS_COPY = [
  // page
  "Alert management",
  "Delivery preferences",
  "Where your alerts are delivered and your current plan limits.",
  "Delivery preferences are available on a paid plan. Sign in with an active subscription to view your channels and limits.",
  // component
  "Email alerts",
  "Telegram channel",
  `Email alerts are enabled, up to ${DAILY_EMAIL_CAP} per day.`,
  "Email alerts are enabled with no daily limit.",
  "You are enrolled in the members Telegram channel.",
  "Delivery channels are managed for your plan. These settings are shown for reference and cannot be changed here.",
  "On",
  "Off",
  // nav labels
  ...NAV_LINKS.map((l) => l.label),
];

describe("B-AI-1 — FE3.4 preferences copy is descriptive-only", () => {
  it("contains no directive token", () => {
    expect(() => assertDescriptive(PREFS_COPY)).not.toThrow();
  });
});

describe("isPrefsEntitled — B-CMP-3 gate", () => {
  it("admits only paid and founder", () => {
    expect(isPrefsEntitled("paid")).toBe(true);
    expect(isPrefsEntitled("founder")).toBe(true);
  });

  it("locks out trial and anon", () => {
    for (const tier of ["trial", "anon"] as PrefTier[]) {
      expect(isPrefsEntitled(tier)).toBe(false);
    }
  });
});

describe("deliveryStateForTier — read-only channel state (no-leak)", () => {
  it("returns email + Telegram for paid, with the daily-cap value", () => {
    const state = deliveryStateForTier("paid");
    expect(state.map((c) => c.id)).toEqual(["email", "telegram"]);
    expect(state.every((c) => c.enabled)).toBe(true);
    const email = state.find((c) => c.id === "email");
    expect(email?.detail).toContain(String(DAILY_EMAIL_CAP));
  });

  it("returns the no-limit email detail for founder", () => {
    const email = deliveryStateForTier("founder").find((c) => c.id === "email");
    expect(email?.detail).toBe("Email alerts are enabled with no daily limit.");
  });

  it("returns NOTHING for trial/anon — no channel state leaks to a locked caller", () => {
    for (const tier of ["trial", "anon"] as PrefTier[]) {
      expect(deliveryStateForTier(tier)).toEqual([]);
      // the serialised state a locked caller would hydrate carries no channel value
      const json = JSON.stringify(deliveryStateForTier(tier));
      expect(json).not.toContain("Telegram");
      expect(json).not.toContain(String(DAILY_EMAIL_CAP));
    }
  });

  it("mirrors the backend daily-email cap constant", () => {
    expect(DAILY_EMAIL_CAP).toBe(20);
  });
});

describe("dashboard nav — links the three FE3 surfaces (acceptance #3)", () => {
  it("links filters, history, and preferences", () => {
    expect(NAV_LINKS.map((l) => l.href)).toEqual([
      "/dashboard/filters",
      "/dashboard/history",
      "/dashboard/preferences",
    ]);
  });
});
