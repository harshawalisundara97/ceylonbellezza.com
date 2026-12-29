/**
 * The site's own address, for links that have to be complete: the sitemap,
 * social pictures and structured data. SITE_URL wins once there is an own
 * domain; Vercel fills in the other one by itself.
 */
export function siteUrl(): string {
  const vercel = process.env.VERCEL_PROJECT_PRODUCTION_URL;
  return (process.env.SITE_URL || (vercel ? `https://${vercel}` : "http://localhost:3000")).replace(/\/$/, "");
}
