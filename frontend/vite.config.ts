/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev server runs inside Docker (see docker-compose.yml).
// Calls to /api are forwarded to the FastAPI container, so the browser only
// ever talks to one address (no CORS setup needed).
export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 5173,
    // File-change detection inside Docker on Windows needs polling. Once a second is
    // enough: the default (ten times a second) kept the server so busy reading files that
    // every call to the API had to wait for it.
    watch: { usePolling: true, interval: 1000 },
    proxy: {
      "/api": process.env.API_PROXY_TARGET ?? "http://api:8000",
    },
  },
  // Component tests (npm test): run in a simulated browser (jsdom).
  test: {
    environment: "jsdom",
    setupFiles: "src/test/setup.ts",
    testTimeout: 20_000,
  },
});
