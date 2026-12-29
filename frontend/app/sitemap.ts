import type { MetadataRoute } from "next";
import { getSalonSlugs } from "@/lib/api";
import { siteUrl } from "@/lib/site";

export const dynamic = "force-dynamic";

/** If the API is down this fails, which is better than telling search engines there are no salons. */
export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const base = siteUrl();
  const slugs = await getSalonSlugs();
  return ["/", "/search", "/join", ...slugs.map((slug) => `/salons/${slug}`)].map((path) => ({ url: base + path }));
}
