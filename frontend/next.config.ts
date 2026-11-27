import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "export", // Static export for Netlify
  trailingSlash: true,
  images: { unoptimized: true },
};

export default nextConfig;
