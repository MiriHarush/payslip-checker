import type { NextConfig } from "next";

// Inside Docker the backend is reachable by its service name
const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  // The browser calls /api/... on the same origin; Next.js forwards it to FastAPI.
  // Same origin means no CORS setup is needed.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${BACKEND_URL}/:path*` }];
  },
};

export default nextConfig;
