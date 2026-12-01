import { SEED_SITE } from "./seed";

const SITE_URL = import.meta.env.VITE_SITE_URL ?? `https://${SEED_SITE.domain}`;

/** Standard title/description/Open Graph tags for a page. */
export function pageMeta(title: string, description: string, path = "/") {
  const full = title === "Tamric PCBs" ? title : `${title} · Tamric PCBs`;
  return [
    { title: full },
    { name: "description", content: description },
    { property: "og:title", content: full },
    { property: "og:description", content: description },
    { property: "og:type", content: "website" },
    { property: "og:url", content: `${SITE_URL}${path}` },
    { property: "og:image", content: `${SITE_URL}/og-image.svg` },
    { tagName: "link", rel: "canonical", href: `${SITE_URL}${path}` },
  ];
}
