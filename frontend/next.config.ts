import type { NextConfig } from "next";

// Builds plain files into "out", so any static host works. Security headers are set in frontend/vercel.json.
const nextConfig: NextConfig = { output: "export" };

export default nextConfig;
