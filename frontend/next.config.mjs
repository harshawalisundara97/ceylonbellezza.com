const isDev = process.env.NODE_ENV === "development";
const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// Next.js puts small inline scripts in every page. Allowing only those by a
// per-request code would stop pages from being prepared ahead of time, so
// inline scripts stay allowed; scripts from other sites do not.
const contentSecurityPolicy = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' https: data:", // salons link to their own pictures
  "font-src 'self'",
  `connect-src 'self' ${new URL(apiUrl).origin}${isDev ? " ws:" : ""}`,
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

/** @type {import('next').NextConfig} */
const nextConfig = {
  // Stop `next dev` from writing an AGENTS.md here. This project's rules are in the root CLAUDE.md.
  agentRules: false,
  experimental: { agentUpgrade: false },
  poweredByHeader: false,
  /** Short links for a salon's poster and its pages elsewhere. The sources are also in backend/app/schemas/booking_link.py. */
  async redirects() {
    return [{ source: "/b/:slug/:from(poster|facebook|instagram|whatsapp)", destination: "/salons/:slug?from=:from#book", permanent: false }];
  },
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          { key: "Content-Security-Policy", value: contentSecurityPolicy },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(self)" },
        ],
      },
    ];
  },
};

export default nextConfig;
