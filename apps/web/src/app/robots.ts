import type { MetadataRoute } from "next";
import { env } from "@/lib/env";

export default function robots(): MetadataRoute.Robots {
  return {
    rules: [
      {
        userAgent: "*",
        allow: ["/", "/j/"],
        disallow: [
          "/c/",
          "/report",
          "/login",
          "/start",
          "/hires",
          "/candidates",
          "/approvals",
          "/activity",
          "/settings",
          "/auth/",
          "/bff/",
        ],
      },
    ],
    sitemap: `${env.publicUrl}/sitemap.xml`,
  };
}
