import type { MetadataRoute } from "next";

import { SITE } from "@/lib/seo";

// Served at /robots.txt. Public surface is crawlable; the authenticated dashboard and
// the BFF API proxy are disallowed (tier-gated server-side regardless — B-CMP-3).
export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: "*",
      allow: "/",
      disallow: ["/dashboard/", "/api/"],
    },
    sitemap: new URL("/sitemap.xml", SITE.url).toString(),
    host: SITE.url,
  };
}
