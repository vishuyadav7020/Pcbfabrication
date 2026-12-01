import { fileURLToPath } from "node:url";

import { reactRouter } from "@react-router/dev/vite";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vite";

const API = process.env.DRPCB_API_URL ?? "http://127.0.0.1:8000";
const S3 = process.env.DRPCB_S3_URL ?? "http://127.0.0.1:8333";
const BUCKET = process.env.S3_BUCKET ?? "drpcb-uploads";

export default defineConfig({
  plugins: [tailwindcss(), reactRouter()],
  resolve: { alias: { "~": fileURLToPath(new URL("./app", import.meta.url)) } },
  server: {
    // Same-origin in dev so Django's session + CSRF cookies just work.
    // Uploads go browser -> /<bucket>/ -> object storage. The Host header is kept
    // (changeOrigin: false) because signed download URLs include it.
    proxy: {
      "/api": { target: API, changeOrigin: false },
      [`/${BUCKET}`]: { target: S3, changeOrigin: false },
    },
    fs: { allow: [".."] }, // ../shared/catalog-seed.json
  },
});
