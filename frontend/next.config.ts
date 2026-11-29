import type { NextConfig } from "next";

// Inside Docker the backend is reachable by its service name
const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000";

// The public static demo has no backend - it reads precomputed files from /demo
const STATIC_DEMO = process.env.NEXT_PUBLIC_STATIC_DEMO === "true";

const nextConfig: NextConfig = {
  // The browser calls /api/... on the same origin; Next.js forwards it to FastAPI.
  // Same origin means no CORS setup is needed.
  async rewrites() {
    if (STATIC_DEMO) return [];
    return [{ source: "/api/:path*", destination: `${BACKEND_URL}/:path*` }];
  },
};

export default nextConfig;
