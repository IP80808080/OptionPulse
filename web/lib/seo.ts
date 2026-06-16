/**
 * SEO / AEO / GEO surface — site constants, descriptive-only marketing copy, and
 * JSON-LD builders. All user-visible strings live here (and in `LANDING_COPY`) so the
 * B-AI-1 frontend copy check can scan them in one place (`__tests__/advice_copy.test.ts`).
 *
 * Every string is DESCRIPTIVE, never directive (B-AI-1): OptionPulse describes observed
 * F&O order flow; it never predicts, recommends, or advises. No "bullish/bearish/buy/
 * sell/smart-money/target/should" language anywhere on this surface.
 */

export const SITE = {
  name: "OptionPulse",
  // Descriptive tagline — observation, not advice.
  tagline: "India F&O order-flow intelligence",
  description:
    "OptionPulse observes and classifies Indian F&O order flow — open interest, " +
    "PCR, gamma exposure, max pain, India VIX, and bulk/block deals across Nifty, " +
    "Bank Nifty, and stock derivatives. It describes what the market did; it does " +
    "not give recommendations.",
  // Canonical site origin; overridable per environment (no secret — public value).
  url: process.env.NEXT_PUBLIC_SITE_URL ?? "https://optionpulse.in",
  locale: "en_IN",
  twitter: "@optionpulse",
} as const;

export const LANDING_COPY = {
  headline: "See the order flow behind India's F&O markets",
  subhead:
    "OptionPulse classifies open-interest shifts, PCR extremes, gamma exposure, max " +
    "pain, India VIX moves, and bulk/block deals into 25 descriptive signal types — " +
    "delivered to a live terminal, email, and messaging channels.",
  // Each feature line states what is observed, not what to do.
  features: [
    {
      title: "Open-interest classification",
      body: "Spikes, velocity, and unwinding are detected per strike and summarised as observed activity.",
    },
    {
      title: "Volatility & positioning context",
      body: "India VIX thresholds, PCR extremes, gamma exposure, and max-pain divergence are reported as measured values.",
    },
    {
      title: "Bulk & block deals",
      body: "Publicly disclosed NSE/BSE bulk and block deals are surfaced with the disclosed quantity and counterparty.",
    },
    {
      title: "Descriptive narratives",
      body: "Every narrative describes what happened in the data. It never predicts a direction or recommends an action.",
    },
  ],
  compliance:
    "OptionPulse is a data and research product, not an investment adviser or research " +
    "analyst. Nothing here is investment advice. Markets carry risk.",
} as const;

/** Build the canonical Next.js Metadata for a page. */
export function buildMetadata(opts?: {
  title?: string;
  description?: string;
  path?: string;
}) {
  const title = opts?.title ? `${opts.title} — ${SITE.name}` : `${SITE.name} — ${SITE.tagline}`;
  const description = opts?.description ?? SITE.description;
  const path = opts?.path ?? "/";
  const canonical = new URL(path, SITE.url).toString();
  return {
    metadataBase: new URL(SITE.url),
    title,
    description,
    alternates: { canonical },
    openGraph: {
      type: "website",
      siteName: SITE.name,
      title,
      description,
      url: canonical,
      locale: SITE.locale,
    },
    twitter: {
      card: "summary_large_image",
      site: SITE.twitter,
      title,
      description,
    },
    robots: { index: true, follow: true },
  };
}

/** Organization JSON-LD (site-wide). */
export function organizationJsonLd() {
  return {
    "@context": "https://schema.org",
    "@type": "Organization",
    name: SITE.name,
    url: SITE.url,
    description: SITE.description,
  };
}

/** WebApplication JSON-LD for the landing page (AEO/GEO answer surface). */
export function webApplicationJsonLd() {
  return {
    "@context": "https://schema.org",
    "@type": "WebApplication",
    name: SITE.name,
    applicationCategory: "FinanceApplication",
    operatingSystem: "Web",
    url: SITE.url,
    description: SITE.description,
    inLanguage: "en-IN",
    disclaimer: LANDING_COPY.compliance,
  };
}
