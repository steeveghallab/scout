import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  test: {
    projects: [
      { test: { name: "server", include: ["lib/**/*.test.ts", "app/**/*.test.ts", "scripts/**/*.test.ts", "proxy.test.ts"], environment: "node" } },
      { extends: true, test: { name: "screen", include: ["app/**/*.test.tsx"], environment: "jsdom" } },
    ],
  },
});
