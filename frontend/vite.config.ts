import { fileURLToPath } from "node:url";

import { reactRouter } from "@react-router/dev/vite";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vite";

const API = process.env.DRPCB_API_URL ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [tailwindcss(), reactRouter()],
  resolve: { alias: { "~": fileURLToPath(new URL("./app", import.meta.url)) } },
  server: {
    // Same-origin in dev so Django's session + CSRF cookies just work.
    proxy: { "/api": { target: API, changeOrigin: false } },
    fs: { allow: [".."] }, // ../shared/catalog-seed.json
  },
});
