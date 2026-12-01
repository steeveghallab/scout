import { join } from "node:path";
import type { NextConfig } from "next";

// lib/profiles.ts reads config/profiles.yaml, outside site/: the trace starts at the repository so that file
// ships with the pages on Vercel.
const nextConfig: NextConfig = {
  outputFileTracingRoot: join(__dirname, ".."),
  outputFileTracingIncludes: { "/": ["../config/profiles.yaml"] },
};

export default nextConfig;
