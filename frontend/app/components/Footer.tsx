import { Link } from "react-router";

import type { Site } from "~/lib/seed";

import { Logo } from "./Header";

export function Footer({ site }: { site: Site }) {
  const year = new Date().getFullYear();
  return (
    <footer className="mt-20 border-t border-line bg-surface">
      <div className="container-page grid gap-10 py-12 sm:grid-cols-2 lg:grid-cols-4">
        <div className="space-y-3">
          <Logo />
          <p className="text-sm text-muted">PCB fabrication and 3D printing. Designs checked by an engineer, built right the first time.</p>
        </div>
        <nav aria-label="Services" className="space-y-2 text-sm">
          <h2 className="font-display text-base">Services</h2>
          <ul className="space-y-1.5">
            <li><Link className="hover:text-accent-text" to="/quote">PCB instant quote</Link></li>
            <li><Link className="hover:text-accent-text" to="/3d-printing">3D printing (FDM &amp; resin)</Link></li>
            <li><Link className="hover:text-accent-text" to="/capabilities">Capabilities</Link></li>
            <li><Link className="hover:text-accent-text" to="/how-it-works">How it works</Link></li>
            <li><Link className="hover:text-accent-text" to="/faq">FAQ</Link></li>
          </ul>
        </nav>
        <nav aria-label="Legal" className="space-y-2 text-sm">
          <h2 className="font-display text-base">Policies</h2>
          <ul className="space-y-1.5">
            <li><Link className="hover:text-accent-text" to="/legal/privacy">Privacy policy</Link></li>
            <li><Link className="hover:text-accent-text" to="/legal/terms">Terms of service</Link></li>
            <li><Link className="hover:text-accent-text" to="/legal/refunds">Refunds &amp; cancellation</Link></li>
            <li><Link className="hover:text-accent-text" to="/legal/shipping">Shipping policy</Link></li>
          </ul>
        </nav>
        <address className="space-y-1.5 text-sm not-italic">
          <h2 className="font-display text-base">Contact</h2>
          <p><a className="hover:text-accent-text" href={`mailto:${site.email}`}>{site.email}</a></p>
          <p><a className="hover:text-accent-text" href={site.whatsapp_url} rel="noopener">WhatsApp {site.phone_display}</a></p>
          <p className="text-muted">
            {site.address_line1}, {site.address_line2}
            <br />
            {site.city}, {site.state} {site.pincode}
          </p>
        </address>
      </div>
      <div className="border-t border-line">
        <div className="container-page flex flex-col gap-1 py-4 text-xs text-muted sm:flex-row sm:justify-between">
          <p>© {year} {site.legal_name}</p>
          <p className="spec">GSTIN {site.gstin || "—"}</p>
        </div>
      </div>
    </footer>
  );
}
