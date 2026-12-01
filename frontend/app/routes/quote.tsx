import { Link } from "react-router";

import { PageHeader } from "~/components/PageHeader";
import { useSite } from "~/lib/context";
import { pageMeta } from "~/lib/meta";

export const meta = () =>
  pageMeta("Instant quote", "Upload your Gerber ZIP and get an instant PCB price with GST and dispatch date.", "/quote");

/** Placeholder until Phase 2 (upload, parsing, preview and pricing engine). */
export default function Quote() {
  const site = useSite();
  return (
    <>
      <PageHeader eyebrow="Instant quote" title="Upload Gerbers, get a price">
        Online quoting is being built and will be live soon.
      </PageHeader>
      <div className="container-page py-12">
        <div className="card max-w-2xl border-dashed p-8">
          <h2 className="text-xl">Need boards now?</h2>
          <p className="mt-2 text-muted">
            Email your Gerber ZIP with quantity, thickness, finish and colour, and we'll reply with a price within one working day.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <a className="btn btn-primary" href={`mailto:${site.email}?subject=Quote%20request`}>Email your files</a>
            <a className="btn btn-outline" href={site.whatsapp_url} rel="noopener">WhatsApp</a>
            <Link className="btn btn-outline" to="/capabilities">Check capabilities</Link>
          </div>
        </div>
      </div>
    </>
  );
}
