import { defineConfig } from "vite";
const target = "http://127.0.0.1:" + (process.env.API_PORT || 8000);
export default defineConfig({
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("/recharts/") || id.includes("/d3-")) return "chart";
          if (id.includes("/react-dom/") || id.includes("/react/"))
            return "react";
        },
      },
    },
  },
  server: {
    host: "127.0.0.1",
    strictPort: true,
    fs: { strict: true },
    proxy: Object.fromEntries(
      [
        "/v1",
        "/admin",
        "/ready",
        "/health",
        "/files",
        "/metrics",
        "/swagger",
        "/openapi.json",
      ].map((k) => [k, target]),
    ),
  },
});
