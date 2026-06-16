import type { Metadata } from "next";
import type { ReactNode } from "react";

import { buildMetadata, organizationJsonLd } from "@/lib/seo";

export const metadata: Metadata = buildMetadata();

// Swiss / International Typographic Style — light ground, near-black text, a single
// red accent (ADR-0025 UI direction). A neo-grotesque system font stack avoids a
// build-time network font fetch. Full design tokens land in FE1.6; this establishes
// the baseline theme inline (no globals.css yet — kept to the FE1.3 file set).
const bodyStyle: React.CSSProperties = {
  margin: 0,
  background: "#ffffff",
  color: "#111111",
  fontFamily: 'Inter, "Helvetica Neue", Helvetica, Arial, sans-serif',
  lineHeight: 1.5,
  WebkitFontSmoothing: "antialiased",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body style={bodyStyle}>
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(organizationJsonLd()) }}
        />
        {children}
      </body>
    </html>
  );
}
