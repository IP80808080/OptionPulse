/**
 * Frontend descriptive-only copy gate (B-AI-1) — the browser-side mirror of the
 * backend advice filter. Any UI / SEO / JSON-LD / OpenGraph string that crosses from
 * description into prediction or recommendation is an unregistered-investment-advice
 * risk under SEBI (IA) Regs 2013. This module flags directive tokens so the unit test
 * (`__tests__/advice_copy.test.ts`) fails CI before such copy can ship.
 *
 * Pure + dependency-free so it runs anywhere (vitest, node, the build).
 */

import bannedData from "./banned_tokens.json";

// Directive / predictive tokens that must never appear in user-facing copy.
// Word-boundary matched, case-insensitive. Keep aligned with the backend filter intent.
export const BANNED_TOKENS: readonly string[] = [
  "bullish",
  "bearish",
  "buy",
  "sell",
  "smart money",
  "price target",
  "target price",
  "should buy",
  "should sell",
  "must buy",
  "must sell",
  "recommend",
  "recommendation",
  "we advise",
  "our advice",
  "guaranteed",
  "sure shot",
  "multibagger",
  "will rise",
  "will fall",
  "will go up",
  "will go down",
];

/** Recursively collect every string value from a value (string | array | object). */
export function collectStrings(value: unknown): string[] {
  if (typeof value === "string") return [value];
  if (Array.isArray(value)) return value.flatMap(collectStrings);
  if (value && typeof value === "object") {
    return Object.values(value as Record<string, unknown>).flatMap(collectStrings);
  }
  return [];
}

export interface AdviceViolation {
  token: string;
  text: string;
}

function tokenRegex(token: string): RegExp {
  // Escape regex specials, then bound by non-word edges (handles multi-word tokens).
  const escaped = token.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return new RegExp(`(^|[^a-z0-9])${escaped}([^a-z0-9]|$)`, "i");
}

const COMPILED = BANNED_TOKENS.map((t) => ({ token: t, re: tokenRegex(t) }));

/** Return every (token, text) pair where a banned directive token appears. */
export function findAdviceViolations(values: unknown): AdviceViolation[] {
  const out: AdviceViolation[] = [];
  for (const text of collectStrings(values)) {
    for (const { token, re } of COMPILED) {
      if (re.test(text)) out.push({ token, text });
    }
  }
  return out;
}

/** Throw if any directive token is present (use in tests / build-time guards). */
export function assertDescriptive(values: unknown): void {
  const violations = findAdviceViolations(values);
  if (violations.length > 0) {
    const detail = violations
      .map((v) => `  • "${v.token}" in: ${v.text}`)
      .join("\n");
    throw new Error(`B-AI-1 violation — directive copy detected:\n${detail}`);
  }
}

// ── dynamic-narrative screen (B-AI-1 defence-in-depth) ───────────────────────────────
//
// Narratives are generated + advice-filtered by the BACKEND (services/enrichment/
// advice_filter.py). The frontend re-screens them as defence-in-depth, but it must not
// screen with a WEAKER token set than the backend (BUG-19/BUG-F16: the static-copy
// BANNED_TOKENS above is curated for marketing prose and intentionally omits inflected
// forms like "predicts"/"recommends", which appear in legitimate negated UI copy —
// "it never predicts"). NARRATIVE_BANNED_TOKENS is the SINGLE-SOURCED mirror of the
// backend `_PROHIBITED` set (web/lib/banned_tokens.json; a Python drift test fails CI if
// it diverges), so the narrative screen can never fall below backend coverage.

/** Backend `_PROHIBITED` mirror — the authoritative dynamic-narrative token set. */
export const NARRATIVE_BANNED_TOKENS: readonly string[] = (
  bannedData as { tokens: string[] }
).tokens;

// Narrative screen scans the UNION of the curated UI tokens and the backend mirror —
// stricter than either alone (a narrative should never carry a directive token at all).
const NARRATIVE_COMPILED = [
  ...new Set([...BANNED_TOKENS, ...NARRATIVE_BANNED_TOKENS]),
].map((t) => tokenRegex(t));

/**
 * Defence-in-depth narrative screen (B-AI-1). Returns the text if it carries no directive
 * token, a neutral notice if it does, or `null` for empty input — so a rendered narrative
 * ALWAYS passes the copy gate. Call this SERVER-SIDE before hydration (BUG-F3) so a raw
 * directive narrative never enters the client payload, and again client-side as a backstop.
 */
export function screenNarrative(text: string | undefined | null): string | null {
  if (!text) return null;
  for (const re of NARRATIVE_COMPILED) {
    if (re.test(text)) return "Description withheld pending review.";
  }
  return text;
}
