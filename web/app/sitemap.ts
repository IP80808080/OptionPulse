import type { MetadataRoute } from "next";

import { SITE } from "@/lib/seo";

// Served at /sitemap.xml (Next App Router convention). Only the public landing route
// exists in FE1.3; authenticated dashboard routes are added as they land (FE1.5/1.6).
export default function sitemap(): MetadataRoute.Sitemap {
  return [
    {
      url: SITE.url,
      changeFrequency: "daily",
      priority: 1,
    },
  ];
}
