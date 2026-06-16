/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // The dashboard reads ONLY the OptionPulse backend over HTTP — never Redpanda /
  // ClickHouse / Valkey directly. No client-side secrets (B-SEC-1): any backend base
  // URL is a build-time public value, never a credential.
  poweredByHeader: false,
};

export default nextConfig;
