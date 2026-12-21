import type { MetadataRoute } from "next";
import { env } from "@/lib/env";

export default function sitemap(): MetadataRoute.Sitemap {
  return [{ url: `${env.publicUrl}/`, changeFrequency: "monthly", priority: 1 }];
}
