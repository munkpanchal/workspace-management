import tailwindcss from "@tailwindcss/vite";
import { tanstackRouter } from "@tanstack/router-plugin/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [tanstackRouter({ target: "react", autoCodeSplitting: true }), react(), tailwindcss()],
  resolve: { alias: { "@": new URL("./src", import.meta.url).pathname } },
  server: {
    // The one frontend origin (also the Docker dev web port and the API's ALLOWED_ORIGINS).
    // Fail if it is busy instead of drifting to a port the API would reject.
    port: 5173,
    strictPort: true,
    // One origin: the browser only talks to Vite, which forwards /api.
    proxy: { "/api": { target: process.env["API_PROXY_TARGET"] ?? "http://localhost:8000" } },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test-setup.ts"],
    // Node fetch needs an absolute URL; the app itself uses the page origin.
    env: { VITE_API_BASE_URL: "http://localhost" },
  },
});
