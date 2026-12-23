/** @type {import('next').NextConfig} */
const nextConfig = {
  // Stop `next dev` from writing an AGENTS.md here. This project's rules are in the root CLAUDE.md.
  agentRules: false,
  experimental: { agentUpgrade: false },
};

export default nextConfig;
