import type { Config } from "@react-router/dev/config";

/**
 * Static build: public pages are prerendered to HTML at build time (SEO);
 * everything else (quote, dashboard, admin) falls back to the client-side SPA.
 * Django serves /api; nginx serves this build in production.
 */
export const PUBLIC_PATHS = [
  "/",
  "/capabilities",
  "/how-it-works",
  "/faq",
  "/contact",
  "/quote",
  "/3d-printing",
  "/legal/privacy",
  "/legal/terms",
  "/legal/refunds",
  "/legal/shipping",
];

export default {
  ssr: false,
  prerender: PUBLIC_PATHS,
} satisfies Config;
