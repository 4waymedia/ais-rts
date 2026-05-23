/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",
  async rewrites() {
    return [
      {
        source: "/api/ais-rts/:path*",
        destination: "http://localhost:8000/:path*", // MCP proxy
      },
    ];
  },
};
module.exports = nextConfig;