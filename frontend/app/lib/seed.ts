/**
 * Build-time fallback content. The same JSON seeds the database
 * (backend: manage.py seed_demo), so prerendered pages match a fresh install.
 */
import seed from "../../../shared/catalog-seed.json";

export type Site = typeof seed.site & { whatsapp_url?: string };
export type Capability = { category: string; parameter: string; value: string; notes: string };
export type Faq = { question: string; answer: string; category: string; show_on_home: boolean };

export const SEED_SITE: Site = { ...seed.site, whatsapp_url: `https://wa.me/${seed.site.whatsapp}` };
export const SEED_CAPABILITIES: Capability[] = seed.capabilities;
export const SEED_FAQS: Faq[] = seed.faqs;
