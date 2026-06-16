import { LANDING_COPY, SITE, webApplicationJsonLd } from "@/lib/seo";

// Server Component (default) → server-rendered HTML for SEO/AEO/GEO crawlers.
const ACCENT = "#E4002B";

const styles: Record<string, React.CSSProperties> = {
  main: { maxWidth: 880, margin: "0 auto", padding: "64px 24px" },
  kicker: {
    textTransform: "uppercase",
    letterSpacing: "0.12em",
    fontSize: 13,
    color: ACCENT,
    fontWeight: 600,
    margin: 0,
  },
  h1: { fontSize: 44, lineHeight: 1.1, fontWeight: 700, margin: "12px 0 16px" },
  sub: { fontSize: 19, color: "#333333", maxWidth: 660, margin: 0 },
  grid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))",
    gap: 24,
    marginTop: 56,
  },
  card: { borderTop: `2px solid ${ACCENT}`, paddingTop: 16 },
  cardTitle: { fontSize: 17, fontWeight: 600, margin: "0 0 6px" },
  cardBody: { fontSize: 15, color: "#444444", margin: 0 },
  footer: { marginTop: 64, fontSize: 13, color: "#666666", borderTop: "1px solid #e5e5e5", paddingTop: 16 },
};

export default function HomePage() {
  return (
    <main style={styles.main}>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(webApplicationJsonLd()) }}
      />
      <p style={styles.kicker}>{SITE.tagline}</p>
      <h1 style={styles.h1}>{LANDING_COPY.headline}</h1>
      <p style={styles.sub}>{LANDING_COPY.subhead}</p>

      <section style={styles.grid} aria-label="What OptionPulse observes">
        {LANDING_COPY.features.map((f) => (
          <article key={f.title} style={styles.card}>
            <h2 style={styles.cardTitle}>{f.title}</h2>
            <p style={styles.cardBody}>{f.body}</p>
          </article>
        ))}
      </section>

      <footer style={styles.footer}>{LANDING_COPY.compliance}</footer>
    </main>
  );
}
